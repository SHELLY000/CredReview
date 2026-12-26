# SPDX-License-Identifier: MIT
import json,sys
from pathlib import Path
ui=json.loads((Path(__file__).resolve().parents[1]/"src/credreview/static/workbench-labels.json").read_text(encoding="utf8"))
from playwright.sync_api import sync_playwright,expect
from credreview import __version__
from credreview.core import Store,RuleError,verify_bundle
from credreview.research import training_batch

with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=sys.argv[3],headless=True,args=["--no-sandbox","--no-zygote"])

 def sign(name):
    c=browser.new_context()
    p=c.new_page()
    p.goto(sys.argv[1])
    p.locator('#login [name=username]').fill(name)
    p.locator('#login [name=password]').fill("CredReview-demo-2026")
    p.locator('#login button').click()
    expect(p.get_by_role("button",name=ui["logout"])).to_be_visible()
    return p

 analyst=sign("analyst")
 expect(analyst.locator("#migrationReleaseNotice")).to_be_visible()
 assert analyst.locator("#release").count()==0
 analyst.locator("#newBatch").click()
 expect(analyst.locator("#migrationOpenNotice")).to_be_visible()
 expect(analyst.locator("#createBatch button[type=submit]")).to_be_disabled()
 analyst.locator("#createBatch [name=domain]").fill("different-domain")
 expect(analyst.locator("#migrationOpenNotice")).to_be_hidden()
 expect(analyst.locator("#createBatch button[type=submit]")).to_be_enabled()

 a=sign("audit1")
 a.get_by_role("button",name=ui["audit"]).click()
 form=a.locator("#migrationProposal")
 expect(form).to_be_visible()
 form.locator("[name=data_class]").select_option("internal-pseudonymous")
 form.locator("[name=reason]").fill("The original case belongs to the institution.")
 form.locator("[name=reference]").fill("MIGRATION-A")
 form.locator("button[type=submit]").click()
 expect(a.get_by_role("cell",name="MIGRATION-A",exact=True)).to_be_visible()

 b=sign("audit2")
 b.get_by_role("button",name=ui["audit"]).click()
 confirmation=b.locator("#integrityFollow")
 expect(confirmation).to_be_visible()
 values=confirmation.locator("[name=proposal] option").evaluate_all("(options) => options.map(o=>[o.textContent,o.value])")
 proposal=next(value for label,value in values if ui["legacy"] in label)
 confirmation.locator("[name=proposal]").select_option(proposal)
 confirmation.locator("[name=action]").select_option("confirm")
 confirmation.locator("[name=reason]").fill("Independent confirmation by the second auditor.")
 confirmation.locator("[name=reference]").fill("MIGRATION-B")
 confirmation.locator("button[type=submit]").click()
 expect(b.get_by_role("cell",name="MIGRATION-B",exact=True)).to_be_visible()
 expect(b.locator("#migrationProposal")).to_have_count(0)
 browser.close()

db=Store(sys.argv[2])
assert db.migration_status("analyst")=={"domains":{}}
try:
 d={**training_batch("NEW-CASE","Institution"),"data_class":"internal-pseudonymous"}
 db.open_batch("analyst",d)
except RuleError as error:
 assert "formal restriction" in str(error)
else:
 raise AssertionError("The reclassified institution restriction must remain effective")
state=db.batch("analyst","OLD-APPROVED")
try:
 db.release("analyst","OLD-APPROVED",{"authorisation":state["authorisation"]["seq"],"reference":"V3-RELEASE"})
except RuleError as error:
 assert "formal restriction" in str(error)
else:
 raise AssertionError("Affected registration must remain blocked")
with db.tx() as q:
 events=Store.events(q)
linked=[event for event in events
        if event["type"]=="integrity_proposed" and event["payload"].get("legacy_proposal") is not None]
confirmed=[event for event in events
           if event["type"]=="integrity_confirmed" and event["payload"].get("legacy_proposal") is not None]
assert linked and confirmed, "The migration flow must record a link and its confirmation"
mixed=verify_bundle(db.export("audit1"))
print(json.dumps({"source_version":"0.1.0","tested_version":__version__,
                  "institution_opening_and_registration_blocked_while_pending":True,
                  "browser_classification_second_auditor_confirmed":True,
                  "confirmed_institution_restriction_still_blocks_participation":True,
                  "original_link":linked[-1]["payload"]["legacy_proposal"],
                  "confirmation_sequence":confirmed[-1]["seq"],
                  "mixed_version_ledger_verified_through":mixed["seq"]},indent=2))
