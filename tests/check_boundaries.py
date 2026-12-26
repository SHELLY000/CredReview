# SPDX-License-Identifier: MIT
"""Independent payable-cent and scope checks for structured English clauses."""
from credreview.rules_en import compose,reading
from credreview.oversight import check_addition,check_snapshot
from credreview.core import RuleError
from itertools import product
import csv,operator as op
from pathlib import Path
out=Path('grids');out.mkdir(exist_ok=True)
def blocked(func,*args):
    try:func(*args)
    except RuleError as e:
        if e.status!=409 or 'Rule conflict' not in str(e): raise
        return True
    return False
def record(a,b,want):
    x,y=compose(a),compose(b)
    first,second=dict(id=23,clause=x),dict(id=36,clause=y)
    results=[blocked(check_addition,y,[first]),blocked(check_snapshot,[first,second]),
             blocked(check_addition,x,[second]),blocked(check_snapshot,[second,first])]
    return [x,y,want,*results,all(r==want for r in results)]
def save(file,rows):
    with open(out/file,'w',encoding='utf-8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['First','Second','ConflictExpected','AddAB','OpenAB','AddBA','OpenBA','Match'])
        w.writerows(rows)
    print(file,len(rows),sum(x[2] for x in rows),sum(x[-1] for x in rows),flush=True)
    assert all(r[-1] for r in rows)
def rule(effect,scope='all',operator='',amount='',subject='contracts'):
    return dict(action=effect,subject=subject,scope=scope,operator=operator,amount=amount)
ops={'<':op.lt,'<=':op.le,'=':op.eq,'>=':op.ge,'>':op.gt}
# With all thresholds in [0,5], 6 cents represents every amount beyond the largest bound.
bounds=[(symbol,cents) for symbol,cents in product(ops,range(6)) if (symbol,cents)!=('<',0)]
rows=[]
for (s,i),(t,j) in product(bounds,repeat=2):
    a=rule('include',operator=s,amount=f'0.{i:02}')
    b=rule('exclude',operator=t,amount=f'0.{j:02}')
    want=any(ops[s](k,i) and ops[t](k,j) for k in range(7))
    rows.append(record(a,b,want))
save('cents.csv',rows)
# Model the supported scope dimensions as sets of simultaneous attributes.
axes=[('domestic','foreign'),('matured','unmatured'),('fixed rate','floating rate'),('buyer-confirmed','unconfirmed')]
worlds=[set(s)|{'all','supplier-confirmed'} for s in product(*axes)]
values=sorted(set.union(*worlds))
rows=[]
for s,t in product(values,repeat=2):
    rows.append(record(rule('include',s),rule('exclude',t),any({s,t}<=w for w in worlds)))
save('scopes.csv',rows)
bad=[dict(operator='=',amount=i) for i in [1,1.9,True,None,'01','-.2','-1','0.001','1000000000000','1,500','1e5','']] + [dict(action='count'),dict(scope='north'),dict(subject='students'),dict(other=1),dict(operator='<',amount='0'),dict(amount='1.00')]
for delta in bad:
    try:compose({**rule('include'),**delta})
    except RuleError:continue
    raise AssertionError(delta)
print("Invalid specs rejected",len(bad))
