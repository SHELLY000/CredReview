# SPDX-License-Identifier: MIT
import sys
from credreview.core import Store,RuleError
from credreview.research import DEMO_PASSWORD,configure,training_batch,PANEL
store=Store(sys.argv[1])
configure(store,DEMO_PASSWORD)
data={**training_batch("OLD-APPROVED","Legacy institutional case awaiting registration"),"data_class":"internal-pseudonymous"}
store.open_batch("analyst",data)
for user in PANEL[:3]:
 store.ballot(user,"OLD-APPROVED",{"candidate":"LC-018","reason":"Audit fixture supports the original credit ranking"})
store.tally_batch("analyst","OLD-APPROVED")
auth=store.authorise("audit1","OLD-APPROVED",{"action":"uphold","candidate":"LC-018","reason":"Approved before migration","reference":"LEGACY-AUTH"})
rec=store.integrity("audit1",{"action":"propose","reviewer":PANEL[0],"domain":"working-capital","reason":"Active confirmed institution restriction","reference":"LEGACY-A"})
store.integrity("audit2",{"action":"confirm","proposal":rec["seq"],"reason":"Confirmed in the first version","reference":"LEGACY-B"})
try:
 store.release("analyst","OLD-APPROVED",{"authorisation":auth["seq"],"reference":"LEGACY-REG"})
except RuleError as exc:
 assert "formal restriction" in str(exc)
else:
 raise AssertionError("v0.1.0 should block the affected registration")
print("v0.1.0 case and active integrity restriction created and tested")
