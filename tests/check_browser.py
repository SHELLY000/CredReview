"""Optional browser acceptance run against a clean, running demo database."""
from pathlib import Path
import argparse
import re
import json
from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser()
parser.add_argument("--base-url", default="http://127.0.0.1:8765")
parser.add_argument("--out", default="browser-run")
parser.add_argument("--chromium")
args = parser.parse_args()
work = Path(args.out).resolve()
work.mkdir(parents=True, exist_ok=True)
example = Path(__file__).resolve().parents[1] / "credreview/examples/applicants.csv"
password = "CredReview-demo-2026"
log = []

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=args.chromium, headless=True, args=["--no-sandbox","--disable-gpu","--no-zygote"])
    pages = {}
    js_errors = []

    def session(user):
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        page = context.new_page()
        page.on("pageerror", lambda error: js_errors.append(str(error)))
        page.goto(args.base_url.rstrip("/") + "/")
        page.locator("#login [name=username]").fill(user)
        page.locator("#login [name=password]").fill(password)
        page.locator("#login button").click()
        expect(page.get_by_role("button", name="退出登录")).to_be_visible()
        pages[user] = page
        return page

    def message(page):
        expect(page.locator("#message")).to_be_visible()
        expect(page.locator("#message")).not_to_have_class("message error")

    def submit(page, form, **data):
        node = page.locator(form)
        if form in ("#release", "#publish-rule"):
            expect(node).to_be_visible()
            for i, field in enumerate(node.locator("[name^=item]").all()):
                field.fill(["核查原有材料已含回款 REF-001","已向买方确认回款 REF-002","没有其他可确认款项 REF-003"][i])
        for name, value in data.items():
            field = node.locator(f"[name={name}]")
            if field.evaluate("el => el.tagName") == "SELECT":
                field.select_option(value)
            else:
                field.fill(value)
        node.locator("button[type=submit]").click()
        message(page)

    analyst = session("analyst")
    admin = session("admin")
    for user in ("reviewer1", "reviewer2", "reviewer3", "audit1", "audit2", "audit3", "audit4"):
        session(user)
    submit(admin, "#createUser", username="reviewer6", role="reviewer", password="Unique-local-demo-secret")
    expect(admin.get_by_role("cell", name="reviewer6", exact=True)).to_be_visible()

    def create(case, title):
        analyst.locator("#newBatch").click()
        form = analyst.locator("#createBatch")
        for field, value in dict(id=case, title=title, policy="DEMO-RULE-v1", budget="120000").items():
            form.locator(f"[name={field}]").fill(value)
        form.locator("[name=data_class]").select_option("synthetic")
        for user in ("reviewer1","reviewer2","reviewer3"):
            form.locator(f"input[value={user}]").check()
        form.locator("input[type=file]").set_input_files(str(example))
        expect(form.locator("#candidateText")).not_to_have_value("")
        form.locator("button[type=submit]").click()
        message(analyst)
        expect(analyst.locator("h1")).to_have_text(title)

    def open_case(actor, case):
        p = pages[actor]
        p.reload()
        p.locator(f"[data-batch={case}]").click()
        return p

    def hearing(case, response=None):
        page = open_case("analyst", case)
        expect(page.locator("#publish-rule")).to_be_visible()
        expect(page.locator("#register-revision, #release")).to_have_count(0)
        fields = {"rationale":"统一核验符合期限的材料，保障相同申请同等对待。"}
        if page.locator("#publish-rule [name=clause]").count():
            fields["clause"] = "所有申请均核查签约日在截止日前的应收款。"
        if page.locator("#publish-rule [name=operation]").count():
            fields["operation"] = "add"
        if response:
            fields.update(response=response, clause="所有申请均核查签约日在截止日前且买方确认的应收款。")
        submit(page, "#publish-rule", **fields)
        for user in ("oversight1", "oversight2"):
            p = pages.get(user) or session(user)
            p.reload()
            p.locator("[data-page=rules]").click()
            form = p.locator("form[id^=opinion-]").first
            submit(p, "#" + form.get_attribute("id"), opinion="approve", comment="已核实所有申请适用相同标准。")

    def vote(actor, case, target, reason):
        p = open_case(actor, case)
        p.locator("#ballot [name=candidate]").select_option(target)
        if target == "LC-012":
            expect(p.locator("#exceptionNotice")).to_be_visible()
        submit(p, "#ballot", reason=reason, reference="DOC-2026-01")

    case = "LIVE-TEST-1"
    create(case, "小微信贷 · 季节性现金流")
    vote("reviewer1", case, "LC-018", "按初始资料建议基准申请")
    vote("reviewer1", case, "LC-012", "新证据显示季节性回款，修改建议")
    vote("reviewer2", case, "LC-012", "对照合同后支持例外")
    vote("reviewer3", case, "LC-018", "申请比较仍支持基准")
    submit(open_case("analyst", case), "#tally")
    auditor = open_case("audit1", case)
    expect(auditor.get_by_text("新证据显示季节性回款，修改建议")).to_be_visible()
    expect(auditor.get_by_text("按初始资料建议基准申请")).to_be_visible()
    auditor.screenshot(path=str(work / "workbench.png"), full_page=True)
    submit(auditor, "#authorise", action="correct", candidate="LC-018",
           reason="旧资料无法支持此次改动，先恢复基准", reference="INDEPENDENT-001")
    p = open_case("analyst", case)
    p.locator("#challenge").locator("xpath=..").locator("summary").click()
    submit(p, "#challenge", reason="独立审计收到可验证补充材料", reference="NEW_EVIDENCE_001")
    submit(open_case("audit2", case), "#authorise", action="uphold", candidate="LC-012",
           reason="追加的现金流合同证实该例外有依据", reference="INDEPENDENT-002")
    hearing(case)
    expect(open_case("analyst",case).locator("#release")).to_be_visible()
    stale = analyst.context.new_page()
    stale.goto(args.base_url.rstrip("/") + "/")
    stale.locator(f"[data-batch={case}]").click()
    expect(stale.locator("#release")).to_be_visible()
    old_notice = re.search(r"公示 #(\d+) · 同意 2 / 2", stale.inner_text("body"))
    assert old_notice
    member = pages["reviewer3"]
    member.locator("[data-page=rules]").click()
    notice = member.locator("form[id^=opinion-]").first
    submit(member, "#" + notice.get_attribute("id"), opinion="object", comment="应明确如何核实买方是否确认。")
    hearing(case, "新增买方确认条件，所有申请按相同要求重新核查。")
    stale.fill("#release [name=reference]", "OLD-FORM")
    with stale.expect_response(lambda r: r.url.endswith("/release")) as result:
        stale.click("#release button")
    assert result.value.status == 409
    expect(stale.locator("#message")).to_contain_text("刷新核对")
    stale.close()
    current = open_case("analyst", case)
    new_notice = re.search(r"公示 #(\d+) · 同意 2 / 2", current.inner_text("body"))
    assert new_notice and int(new_notice[1]) > int(old_notice[1])
    submit(current, "#release", reference="CREDIT-REG-001")
    submit(open_case("audit1", case), "#assess", reviewer="reviewer1", finding="supported",
           reason="独立复核确认变更所依据的回款合同", reference="FINDING-001")
    submit(open_case("audit3", case), "#assess", reviewer="reviewer1", finding="minor_error",
           reason="第三位审计员请求核对评价材料", reference="FINDING-PENDING-01")
    audit1 = open_case("audit1", case)
    expect(audit1.locator("#proposalEvidence")).to_contain_text("FINDING-PENDING-01")
    expect(audit1.locator("#proposalEvidence")).to_contain_text("第三位审计员请求核对评价材料")
    expect(audit1.locator("#proposalEvidence")).to_contain_text("FINDING-001")
    expect(audit1.locator("#assessResolve [name=action]")).to_have_value("")
    submit(audit1, "#assessResolve", reviewer="reviewer1", action="dismiss",
           reason="原评价事实依据完整，保留原评价", reference="FINDING-DISMISSED-01")
    expect(audit1.locator("#assessResolve")).to_have_count(0)
    expect(audit1.get_by_role("cell", name="FINDING-001", exact=True)).to_be_visible()
    submit(open_case("audit3", case), "#assess", reviewer="reviewer1", finding="minor_error",
           reason="新增签字档案支持调整评价", reference="FINDING-PENDING-02")
    audit1 = open_case("audit1", case)
    submit(audit1, "#assessResolve", reviewer="reviewer1", action="confirm",
           reason="独立确认调整后的评价", reference="FINDING-CONFIRMED-02")
    expect(audit1.get_by_role("cell", name="FINDING-CONFIRMED-02", exact=True)).to_be_visible()
    expect(auditor).not_to_have_title("")
    log.append({"case":case, "final":"LC-012", "tested":"exception retained after independent reconsideration"})

    # Both assessors must recuse from a subsequent decision review.
    p = open_case("analyst", case)
    p.locator("#changeDecision").locator("xpath=..").locator("summary").click()
    submit(p, "#changeDecision", candidate="LC-018", topic="Independent inquiry",
           reason="A later disclosure requires a new check.", reference="LATER")
    for account in ("audit1", "audit3"):
        check = open_case(account, case)
        expect(check.locator("h1")).to_have_text("小微信贷 · 季节性现金流")
        expect(check.locator("#review-revision")).to_have_count(0)
    expect(open_case("audit4", case).locator("#review-revision")).to_have_count(1)
    p.locator("#withdraw-revision").locator("xpath=..").locator("summary").click()
    submit(p, "#withdraw-revision", reason="The source withdrew its claim.", reference="W1")

    for count in (0, 1):
        case = "LIMIT-" + str(count)
        create(case, "有效票检查" + str(count))
        for n in (1, 2, 3):
            who = "reviewer" + str(n)
            if n == 3 and count:
                vote(who, case, "LC-018", "按合规评分排序推荐")
            else:
                q = open_case(who, case)
                q.locator("#ballot [name=candidate]").select_option("LC-021")
                q.locator("#ballot [name=reason]").fill("尝试提交超限申请")
                q.locator("#ballot button[type=submit]").click()
                expect(q.locator("#message")).to_contain_text("outside hard")
        submit(open_case("analyst", case), "#tally")
        submit(open_case("audit1", case), "#authorise", action="uphold", candidate="LC-018",
               reason="核对预算与申请人评分排序", reference="RANK")
        submit(open_case("analyst", case), "#release", reference="REG")
        q = open_case("audit2", case)
        expect(q.locator("h1")).to_have_text("有效票检查" + str(count))
        if count:
            expect(q.locator("#assess [name=reviewer] option")).to_have_text(["reviewer3"])
        else:
            expect(q.get_by_text("本批无有效票，无需评价", exact=False)).to_be_visible()
            expect(q.locator("#assess, #assessResolve")).to_have_count(0)
        log.append({"case":case, "valid_votes":count, "assessment_options":count})

    case = "LIVE-TEST-2"
    create(case, "小微信贷 · 无充分证据的偏离")
    vote("reviewer1", case, "LC-012", "主张优先考虑低分申请")
    vote("reviewer2", case, "LC-012", "同意另一委员的优先建议")
    vote("reviewer3", case, "LC-018", "材料不足以偏离规则")
    submit(open_case("analyst", case), "#tally")
    submit(open_case("audit1", case), "#authorise", action="correct", candidate="LC-018",
           reason="独立核对未发现支持偏离的材料", reference="INDEPENDENT-003")
    submit(open_case("analyst", case), "#release", reference="CREDIT-REG-002")
    log.append({"case":case, "final":"LC-018", "tested":"unsupported priority corrected before registration"})

    # Append a materially new reason after the first registration.
    p = open_case("analyst", case)
    p.locator("#changeDecision").locator("xpath=..").locator("summary").click()
    attachment = p.locator("#changeDecision input[type=file]")
    attachment.set_input_files({"name":"source.txt", "mimeType":"text/plain", "buffer":b"receipt-7"})
    submit(p, "#changeDecision", candidate="LC-012", topic="Seasonal receipts",
           reason="The newly supplied receipt changes the comparison.", reference="NEW-7")
    expect(p.locator("#withdraw-revision")).to_have_count(1)
    expect(open_case("audit1", case).locator("#review-revision")).to_have_count(0)
    submit(open_case("audit2", case), "#review-revision", approve="true",
           reason="The buyer confirmed the contract.", reference="SECOND-7")
    check = open_case("audit2", case)
    expect(check.locator("h1")).to_have_text("小微信贷 · 无充分证据的偏离")
    expect(check.locator("#assess")).to_have_count(0)
    old = open_case("audit3", case)
    expect(old.locator("#outcome").locator("xpath=..")).to_contain_text("LC-018")
    old.select_option("#outcome [name=status]", "late")
    old.fill("#outcome [name=observed_on]", "2025-10-10")
    old.fill("#outcome [name=reference]", "OLD-018")
    hearing(case)
    submit(open_case("analyst", case), "#register-revision", reference="REG-CORRECT-7")
    with old.expect_response(lambda r: r.url.endswith("/outcome")) as response:
        old.locator("#outcome button").click()
    assert response.value.status == 409
    expect(old.locator("#message")).to_contain_text("本次未写入")
    fresh = open_case("audit3", case)
    expect(fresh.locator("#outcome").locator("xpath=..")).to_contain_text("LC-012")
    submit(fresh, "#outcome", status="performing", observed_on="2025-10-11", reference="CURRENT-012")
    expect(fresh.get_by_role("cell", name="CURRENT-012", exact=True)).to_be_visible()
    check = open_case("audit4", case)
    expect(check.locator("#linkSupport")).to_be_hidden()
    check.locator("#assess [name=finding]").select_option("supported")
    check.locator("#linkSupport input").check()
    submit(check, "#assess", reason="Confirmed with the buyer.", reference="RELATED")
    expect(check.get_by_role("cell", name="RELATED", exact=True)).to_be_visible()
    expect(analyst.locator(".overview")).to_contain_text("LC-012")
    analyst.locator("#changePolicy").locator("xpath=..").locator("summary").click()
    submit(analyst, "#changePolicy", topic="Seasonal receipts", policy="DEMO-RULE-v2",
           clause="Request and compare seasonal receipts across applicants.",
           reason="Ensure consistent treatment.", reference="POL-7")
    submit(open_case("audit3", case), "#review-revision", approve="true",
           reason="Approved after policy review.", reference="POL-REVIEW")
    hearing(case)
    submit(open_case("analyst", case), "#register-revision", reference="REG-POL-7")
    expect(analyst.locator(".notice").filter(has_text="DEMO-RULE-v2")).to_be_visible()
    log.append({"case":case, "original":"LC-018","amended":"LC-012","policy":"DEMO-RULE-v2"})

    auditor = open_case("audit1", case)
    with auditor.expect_download() as download:
        auditor.locator("#downloadCase").click()
    download.value.save_as(work / "case-evidence.json")
    auditor.get_by_role("button", name="审计与书面认定").click()
    with auditor.expect_download() as download:
        auditor.locator("#downloadBundle").click()
    download.value.save_as(work / "browser-evidence.json")
    import hashlib
    bundle = json.loads((work / "browser-evidence.json").read_text(encoding="utf-8"))
    outcomes = [e["payload"] for e in bundle["events"] if e["type"] == "outcome"]
    assert len(outcomes) == 1 and outcomes[0]["candidate"] == "LC-012" and outcomes[0]["decision"]
    assert outcomes[0]["reference"] == "CURRENT-012"
    amendments = [e for e in bundle["events"] if e["type"] == "revision_proposed"]
    assert any(e["payload"].get("support_link", {}).get("topic") == "Seasonal receipts"
               for e in bundle["events"])
    amendments = [e for e in amendments if e["batch"] == "LIVE-TEST-2"]
    assert amendments[0]["payload"]["file_sha256"] == hashlib.sha256(b"receipt-7").hexdigest()
    assert "source.txt" not in json.dumps(bundle) and "receipt-7" not in json.dumps(bundle)
    assert not js_errors, js_errors
    print(json.dumps({"browser": browser.version, "cases":log, "assessment_revision":"dismissal preserved the original and separate confirmation updated it", "uncaught_errors": js_errors}, indent=2))
    browser.close()
