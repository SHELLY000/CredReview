# SPDX-License-Identifier: MIT
"""Run from an environment containing the tested CredReview wheel.
Prints CSV on standard output. No database or network is required.
"""
import csv
import itertools
import operator
import sys
from fractions import Fraction
from credreview.core import RuleError
from credreview.oversight import check_addition, check_snapshot

operators = {"≤":operator.le,"<":operator.lt,"≥":operator.ge,">":operator.gt,"=":operator.eq}
amounts = ["1.5","4.9999","5","5.0001","15"]
points = list(map(Fraction, amounts))
# A comparison is constant on each open interval between two adjacent thresholds.
probes = sorted(points + [(a+b)/2 for a,b in zip(points,points[1:])] + [Fraction(1),Fraction(16)])

def stopped(fn,*args):
    try:
        fn(*args)
    except RuleError as err:
        if err.status != 409:
            raise
        return True
    return False

def rows():
    pairs = itertools.product(operators, amounts)
    for n, ((op,a),(op2,b)) in enumerate(itertools.product(pairs,repeat=2),1):
        left = {"id":23,"clause":f"Contracts {op} CNY {int(Fraction(a)*10000)} must count."}
        right = {"id":36,"clause":f"Contracts {op2} CNY {int(Fraction(b)*10000)} must not count."}
        witness = next((v for v in probes if operators[op](v,Fraction(a)) and operators[op2](v,Fraction(b))),None)
        expected = witness is not None
        publication = stopped(check_addition,right["clause"],[left])
        opening = stopped(check_snapshot,[left,right])
        answer = lambda value:"conflict" if value else "compatible"
        yield [f"M{n:03}",left["clause"],right["clause"],answer(expected),answer(publication),
               answer(opening), "pass" if publication==opening==expected else "fail",
               "" if witness is None else f"{float(witness*10000):.2f}"]

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8-sig")
    w=csv.writer(sys.stdout,lineterminator="\n")
    w.writerow(["ID","Active","Proposal","Expected","Publication","Opening","Result","Witness_CNY"])
    w.writerows(rows())
