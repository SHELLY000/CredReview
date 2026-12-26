# SPDX-License-Identifier: MIT
"""Optional browser acceptance run against a clean, running demo database."""
from pathlib import Path
import json
ui=json.loads((Path(__file__).resolve().parents[1]/"src/credreview/static/workbench-labels.json").read_text(encoding="utf8"))
import argparse
import re
import os
from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser()
parser.add_argument("--base-url", default="http://127.0.0.1:8765")
parser.add_argument("--out", default="browser-run")
parser.add_argument("--chromium")
parser.add_argument("--preflight-only", action="store_true", help="Check the training database without launching a browser.")
parser.add_argument("--alternate-order", action="store_true",
                    help="Lower the score of the over-budget row to test evidence attribution.")
args = parser.parse_args()
work = Path(args.out).resolve()
work.mkdir(parents=True, exist_ok=True)
example = Path(__file__).resolve().parents[1] / "src/credreview/examples/applicants.csv"
if args.alternate_order:
    source = example.read_text(encoding="utf-8")
    example = work / "alternate-order.csv"
    example.write_text(source.replace("LC-021,2100,", "LC-021,800,"), encoding="utf-8")
password = os.environ.get("CREDREVIEW_DEMO_PASSWORD") or "CredReview-demo-2026"
log = []

with sync_playwright() as pw:
    # Fail before making any case changes when a user accidentally ran demo
    # without --seed. Only the disposable training database is appropriate.
    api = pw.request.new_context(base_url=args.base_url.rstrip("/"))
    try:
        login = api.post("/api/login", data={"username": "analyst", "password": password})
        if not login.ok:
            raise RuntimeError("Training login failed. Check the test database and demo password.")
        for seed_case in ("TRAIN-001", "TRAIN-002"):
            result = api.get("/api/batches/" + seed_case)
            if not result.ok or result.json().get("phase") != "voting":
                raise RuntimeError("Start with a new training database using demo --seed.")
        api.post("/api/logout", headers={"X-CredReview-CSRF": login.json()["csrf"]})
    finally:
        api.dispose()
    if args.preflight_only:
        print("Both seeded training cases are open for voting.")
        raise SystemExit(0)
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
        expect(page.get_by_role("button", name=ui["logout"])).to_be_visible()
        pages[user] = page
        return page

    def message(page):
        expect(page.locator("#message")).to_be_visible()
        expect(page.locator("#message")).not_to_have_class("message error")

    # Keep the business facts with the applicant, even after a ranking change.
    evidence = {
        "LC-012": {"reference":"REF-002","finding":"Buyer confirmation identifies omitted income and the payment date."},
        "LC-018": {"reference":"REF-003","finding":"Original score already included all verified contract receipts."},
        "LC-021": {"reference":"REF-001","finding":"The application exceeds the budget after checking the contract."},
    }

    earlier = dict(evidence, **{"LC-012": {"reference":"PRE-012","finding":"No confirmation yet. Retain the original score."}})

    def submit(page, form, **data):
        node = page.locator(form)
        node.wait_for(state="attached")
        if form in ("#release", "#publish-rule"):
            expect(node).to_be_visible()
            if form=="#publish-rule":
                node.locator("[name=limited]").select_option("no")
                if node.locator("[name=ack]").count():
                    node.locator("[name=ack]").check()
            documents = earlier if form=="#release" and case!="LIVE-TEST-1" else evidence
            for row in node.locator("fieldset[data-applicant]").all():
                identity = row.get_attribute("data-applicant")
                expect(row.locator("legend")).to_contain_text(identity)
                row.locator("[name^=evidence]").fill(documents[identity]["reference"])
                row.locator("[name^=item]").fill(documents[identity]["finding"])
        for name, value in data.items():
            field = node.locator(f"[name={name}]")
            if field.evaluate("el => el.tagName") == "SELECT":
                field.select_option(value)
            else:
                field.fill(value)
        for field in node.locator("[name^=compare_]").all():
            if form == "#publish-rule":
                field.fill("The seasonal check preserves buyer confirmation and due dates.")
            elif data.get("opinion")=="approve":
                field.fill("The added requirement preserves all previous obligations.")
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
        global old_editor
        page = open_case("analyst", case)
        expect(page.locator("#publish-rule")).to_be_visible()
        expect(page.locator("#register-revision, #release")).to_have_count(0)
        fields = {"rationale":"Use the same deadline for all applications."}
        if page.locator("#publish-rule [name=clause]").count():
            fields["clause"] = "Verify the contract date for each applicant."
        if page.locator("#publish-rule [name=operation]").count():
            fields["operation"] = "add"
        if case=="LIVE-TEST-2" and "clause" in fields:
            fields["clause"] = "Verify delivery records for seasonal contracts."
        if response:
            fields.update(response=response, clause="Verify buyer confirmation before the contract deadline.")
        if "clause" in fields:
            builder=page.locator("#publish-rule .english-builder")
            builder.locator("summary").click()
            builder.locator("[data-spec=scope]").select_option("domestic")
            builder.locator("[data-compose]").click()
            expect(page.locator("#publish-rule [name=clause]")).to_have_value("Receipts (domestic) must count.")
            if case=="LIVE-TEST-1" and not response:
                # A failed build must not silently submit the previous clause.
                form=page.locator("#publish-rule")
                field=form.locator("[name=clause]")
                send=form.locator('button[type="submit"]')
                builder.locator("[data-spec=operator]").select_option(">")
                builder.locator("[data-spec=amount]").fill("10.123")
                expect(send).to_be_disabled()
                for attempt in range(2):
                    builder.locator("[data-compose]").click()
                    expect(field).to_have_value("")
                    expect(send).to_be_disabled()
                    if attempt==0:
                        form.locator("[name=keep-old-clause]").check()
                        expect(field).to_have_value("Receipts (domestic) must count.")
                        expect(send).to_be_enabled()
                # Submit a manual edit after failure using a fresh preview.
            elif case=="LIVE-TEST-2":
                fields.pop("clause")
            builder.locator("summary").click()
        submit(page, "#publish-rule", **fields)
        for user in ("oversight1", "oversight2"):
            p = pages.get(user) or session(user)
            p.reload()
            expect(p.locator("[data-page=rules]")).to_have_class("selected")
            form = p.locator("form[id^=opinion-]").first
            submit(p, "#" + form.get_attribute("id"), opinion="approve", comment="I verified the same standard for all applicants.")
            if case=="LIVE-TEST-1" and not response and user=="oversight1":
                old_editor = analyst.context.new_page()
                old_editor.goto(args.base_url.rstrip("/") + "/")
                old_editor.locator(f'[data-batch="{case}"]').click()
                old_editor.locator('summary').filter(has_text=ui["notice_heading"]).click()
                draft=old_editor.locator("#publish-rule")
                for name, value in dict(clause="Verify the contract deadline for each applicant.", rationale="Preserve a common deadline.", response="Standardized the deadline across applications.").items():
                    draft.locator(f"[name={name}]").fill(value)
                draft.locator("[name=limited]").select_option("no")
                for i, field in enumerate(draft.locator("[name^=item]").all()):
                    field.fill("Checked dates against the source documents.")
                    draft.locator(f"[name=evidence{i}]").fill(f"DOC-{i}")

    def vote(actor, case, target, reason):
        p = open_case(actor, case)
        p.locator("#ballot [name=candidate]").select_option(target)
        if target == "LC-012":
            expect(p.locator("#exceptionNotice")).to_be_visible()
        submit(p, "#ballot", reason=reason, reference="DOC-2026-01")

    case = "LIVE-TEST-1"
    create(case, "Small business credit - seasonal cash flow")
    vote("reviewer1", case, "LC-018", "Support the baseline given current documents")
    vote("reviewer1", case, "LC-012", "Revise the recommendation after observing seasonal income")
    vote("reviewer2", case, "LC-012", "Contract evidence supports an exception")
    vote("reviewer3", case, "LC-018", "Comparison still favours the baseline")
    submit(open_case("analyst", case), "#tally")
    auditor = open_case("audit1", case)
    expect(auditor.get_by_text("Revise the recommendation after observing seasonal income")).to_be_visible()
    expect(auditor.get_by_text("Support the baseline given current documents")).to_be_visible()
    auditor.screenshot(path=str(work / "workbench.png"), full_page=True)
    submit(auditor, "#authorise", action="correct", candidate="LC-018",
           reason="Revert to baseline until better evidence is provided", reference="INDEPENDENT-001")
    p = open_case("analyst", case)
    p.locator("#challenge").locator("xpath=..").locator(":scope > summary").click()
    submit(p, "#challenge", reason="The independent audit received additional evidence", reference="NEW_EVIDENCE_001")
    submit(open_case("audit2", case), "#authorise", action="uphold", candidate="LC-012",
           reason="The new contract supports an exception", reference="INDEPENDENT-002")
    hearing(case)
    expect(open_case("analyst",case).locator("#release")).to_be_visible()
    stale = analyst.context.new_page()
    stale.goto(args.base_url.rstrip("/") + "/")
    stale.locator(f"[data-batch={case}]").click()
    expect(stale.locator("#release")).to_be_visible()
    old_notice = re.search(ui["notice_result"], stale.inner_text("body"))
    assert old_notice
    member = pages["reviewer3"]
    member.locator("[data-page=rules]").click()
    notice = member.locator("form[id^=opinion-]").first
    submit(member, "#" + notice.get_attribute("id"), opinion="object", comment="Explain how to verify buyer confirmation.")
    with old_editor.expect_response(lambda r: r.url.endswith("/publish-rule")) as attempt:
        old_editor.click("#publish-rule button[type=submit]")
    assert attempt.value.status == 409
    expect(old_editor.locator("#message")).to_contain_text(ui["draft_kept"])
    expect(old_editor.locator("#review-thread")).to_contain_text("how to verify buyer")
    expect(old_editor.locator("#saved-reply")).to_contain_text("Standardized the deadline")
    expect(old_editor.locator("#publish-rule [name=clause]")).to_have_value("Verify the contract deadline for each applicant.")
    expect(old_editor.locator("#publish-rule [name=evidence0]")).to_have_value("DOC-0")
    expect(old_editor.locator("#publish-rule [name=ack]")).not_to_be_checked()
    expect(old_editor.locator("#publish-rule [name=response]")).to_have_value("")
    old_editor.close()
    hearing(case, "Added confirmation and reviewed the entire shortlist again.")
    stale.fill("#release [name=reference]", "OLD-FORM")
    with stale.expect_response(lambda r: r.url.endswith("/release")) as result:
        stale.click("#release button")
    assert result.value.status == 409
    expect(stale.locator("#message")).to_contain_text(ui["refresh"])
    stale.close()
    current = open_case("analyst", case)
    new_notice = re.search(ui["notice_result"], current.inner_text("body"))
    assert new_notice and int(new_notice[1]) > int(old_notice[1])
    submit(current, "#release", reference="CREDIT-REG-001")
    submit(open_case("audit1", case), "#assess", reviewer="reviewer1", finding="supported",
           reason="Independent review confirms the receipts contract", reference="FINDING-001")
    submit(open_case("audit3", case), "#assess", reviewer="reviewer1", finding="minor_error",
           reason="A third auditor requested a review of grading evidence", reference="FINDING-PENDING-01")
    audit1 = open_case("audit1", case)
    expect(audit1.locator("#proposalEvidence")).to_contain_text("FINDING-PENDING-01")
    expect(audit1.locator("#proposalEvidence")).to_contain_text("A third auditor requested a review of grading evidence")
    expect(audit1.locator("#proposalEvidence")).to_contain_text("FINDING-001")
    expect(audit1.locator("#assessResolve [name=action]")).to_have_value("")
    submit(audit1, "#assessResolve", reviewer="reviewer1", action="dismiss",
           reason="Original finding retained after review", reference="FINDING-DISMISSED-01")
    expect(audit1.locator("#assessResolve")).to_have_count(0)
    expect(audit1.get_by_role("cell", name="FINDING-001", exact=True)).to_be_visible()
    submit(open_case("audit3", case), "#assess", reviewer="reviewer1", finding="minor_error",
           reason="Additional signed records support the amended finding", reference="FINDING-PENDING-02")
    audit1 = open_case("audit1", case)
    submit(audit1, "#assessResolve", reviewer="reviewer1", action="confirm",
           reason="Independent confirmation of the revised finding", reference="FINDING-CONFIRMED-02")
    expect(audit1.get_by_role("cell", name="FINDING-CONFIRMED-02", exact=True)).to_be_visible()
    expect(auditor).not_to_have_title("")
    log.append({"case":case, "final":"LC-012", "tested":"exception retained after independent reconsideration"})

    # Both assessors must recuse from a subsequent decision review.
    p = open_case("analyst", case)
    p.locator("#changeDecision").locator("xpath=..").locator(":scope > summary").click()
    submit(p, "#changeDecision", candidate="LC-018", topic="Independent inquiry",
           reason="A later disclosure requires a new check.", reference="LATER")
    for account in ("audit1", "audit3"):
        check = open_case(account, case)
        expect(check.locator("h1")).to_have_text("Small business credit - seasonal cash flow")
        expect(check.locator("#review-revision")).to_have_count(0)
    expect(open_case("audit4", case).locator("#review-revision")).to_have_count(1)
    p.locator("#withdraw-revision").locator("xpath=..").locator(":scope > summary").click()
    submit(p, "#withdraw-revision", reason="The source withdrew its claim.", reference="W1")

    for count in (0, 1):
        case = "LIMIT-" + str(count)
        create(case, "Valid votes check" + str(count))
        for n in (1, 2, 3):
            who = "reviewer" + str(n)
            if n == 3 and count:
                vote(who, case, "LC-018", "Recommend the eligible top-ranked applicant")
            else:
                q = open_case(who, case)
                q.locator("#ballot [name=candidate]").select_option("LC-021")
                q.locator("#ballot [name=reason]").fill("Attempt to select an over-budget applicant")
                q.locator("#ballot button[type=submit]").click()
                expect(q.locator("#message")).to_contain_text("outside hard")
        submit(open_case("analyst", case), "#tally")
        submit(open_case("audit1", case), "#authorise", action="uphold", candidate="LC-018",
               reason="Check the budget and the rank", reference="RANK")
        submit(open_case("analyst", case), "#release", reference="REG")
        q = open_case("audit2", case)
        expect(q.locator("h1")).to_have_text("Valid votes check" + str(count))
        if count:
            expect(q.locator("#assess [name=reviewer] option")).to_have_text(["reviewer3"])
        else:
            expect(q.get_by_text(ui["no_votes"], exact=False)).to_be_visible()
            expect(q.locator("#assess, #assessResolve")).to_have_count(0)
        log.append({"case":case, "valid_votes":count, "assessment_options":count})

    case = "LIVE-TEST-2"
    create(case, "Small business credit - unsupported departure")
    vote("reviewer1", case, "LC-012", "Recommend the lower ranked application")
    vote("reviewer2", case, "LC-012", "I agree with the proposed exception")
    vote("reviewer3", case, "LC-018", "The baseline should stand")
    submit(open_case("analyst", case), "#tally")
    submit(open_case("audit1", case), "#authorise", action="correct", candidate="LC-018",
           reason="Independent review found no support for departure", reference="INDEPENDENT-003")
    submit(open_case("analyst", case), "#release", reference="CREDIT-REG-002")
    log.append({"case":case, "final":"LC-018", "tested":"unsupported priority corrected before registration"})

    # Append a materially new reason after the first registration.
    p = open_case("analyst", case)
    p.locator("#changeDecision").locator("xpath=..").locator(":scope > summary").click()
    attachment = p.locator("#changeDecision input[type=file]")
    attachment.set_input_files({"name":"source.txt", "mimeType":"text/plain", "buffer":b"receipt-7"})
    submit(p, "#changeDecision", candidate="LC-012", topic="Seasonal receipts",
           reason="The newly supplied receipt changes the comparison.", reference="NEW-7")
    expect(p.locator("#withdraw-revision")).to_have_count(1)
    expect(open_case("audit1", case).locator("#review-revision")).to_have_count(0)
    submit(open_case("audit2", case), "#review-revision", approve="true",
           reason="The buyer confirmed the contract.", reference="SECOND-7")
    check = open_case("audit2", case)
    expect(check.locator("h1")).to_have_text("Small business credit - unsupported departure")
    expect(check.locator("#assess")).to_have_count(0)
    old = open_case("audit3", case)
    expect(old.locator("#outcome [name=observed_on]")).to_have_attribute("max", re.compile(r"^\d{4}-\d{2}-\d{2}$"))
    expect(old.locator("#outcome").locator("xpath=..")).to_contain_text("UTC")
    expect(old.locator("#outcome").locator("xpath=..")).to_contain_text("LC-018")
    old.select_option("#outcome [name=status]", "late")
    old.fill("#outcome [name=observed_on]", "2025-10-10")
    old.fill("#outcome [name=reference]", "OLD-018")
    hearing(case)
    submit(open_case("analyst", case), "#register-revision", reference="REG-CORRECT-7")
    with old.expect_response(lambda r: r.url.endswith("/outcome")) as response:
        old.locator("#outcome button").click()
    assert response.value.status == 409
    expect(old.locator("#message")).to_contain_text(ui["not_saved"])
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
    analyst.locator("#changePolicy").locator("xpath=..").locator(":scope > summary").click()
    submit(analyst, "#changePolicy", operation="add", topic="Seasonal receipts", policy="DEMO-RULE-v2",
           clause="Compare seasonal receipts across applicants.",
           reason="Ensure consistent treatment.", reference="POL-7")
    submit(open_case("audit3", case), "#review-revision", approve="true",
           reason="Approved after policy review.", reference="POL-REVIEW")
    hearing(case)
    submit(open_case("analyst", case), "#register-revision", reference="REG-POL-7")
    expect(analyst.locator(".notice").filter(has_text="DEMO-RULE-v2")).to_be_visible()
    log.append({"case":case, "original":"LC-018","amended":"LC-012","policy":"DEMO-RULE-v2"})

    # The seeded training batches are never tallied. A full-ledger export
    # requires every batch to be sealed or cancelled, so close them first.
    for seed_case in ("TRAIN-001", "TRAIN-002"):
        p = open_case("analyst", seed_case)
        p.locator("#cancel").locator("xpath=..").locator(":scope > summary").click()
        submit(p, "#cancel", reason="Training case closed before browser acceptance export.")

    auditor = open_case("audit1", case)
    with auditor.expect_download() as download:
        auditor.locator("#downloadCase").click()
    download.value.save_as(work / "case-evidence.json")
    auditor.get_by_role("button", name=ui["audit"]).click()
    with auditor.expect_download() as download:
        auditor.locator("#downloadBundle").click()
    download.value.save_as(work / "browser-evidence.json")
    import hashlib
    bundle = json.loads((work / "browser-evidence.json").read_text(encoding="utf-8"))
    publications = [e["payload"] for e in bundle["events"] if e["type"]=="rule_published"]
    assert len(publications)==4
    assert all(row["checks"] == evidence for row in publications)
    order = [x["id"] for x in next(e for e in bundle["events"]
                                   if e["type"]=="batch_opened" and e.get("batch")=="LIVE-TEST-1")["payload"]["candidates"]]
    assert order == (["LC-018","LC-012","LC-021"] if args.alternate_order else ["LC-021","LC-018","LC-012"])
    assert all(e["payload"]["standards_checked"] == earlier for e in bundle["events"]
               if "standards_checked" in e["payload"])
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
