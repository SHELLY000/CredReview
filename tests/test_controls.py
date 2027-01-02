# SPDX-License-Identifier: MIT
"""Regression tests for the two gate formats and selected-case reconciliation."""
import json
from pathlib import Path
from unittest import TestCase
from credreview.core import RuleError, verify_bundle
from credreview.gate import Gate, instructions, pin, word

BASE = Path(__file__).resolve().parents[1] / "reproduction"


def read(folder, name):
    return json.loads((BASE/folder/f"gate-{name}.json").read_bytes())


class ControlTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read("controls","run")["pin"]

    def test_pin(self):
        self.assertEqual(pin({**self.config,"rpc":"http://127.0.0.1"}),self.config)

    def test_invalid_roles(self):
        a,b,c=self.config["participants"]
        for actors in ([a,b], [a,b,c,a], [a,b,a.upper().replace("0X","0x")],
                       [a,"0x"+"0"*40,c], None, [a,1,c]):
            with self.subTest(actors=actors), self.assertRaises(RuleError):
                pin(dict(self.config,participants=actors))

    def test_two_and_three_role_exports(self):
        for folder in ("gate","controls"):
            bundle=read(folder,"ledger")
            report=read(folder,"run")
            self.assertEqual(verify_bundle(bundle,report["checkpoint"])["seq"],34)
            events=bundle["events"]
            plan=instructions(events[13],events[19])
            self.assertEqual("attest" in plan, folder=="controls")
            if folder=="controls":
                self.assertEqual(plan["attest"][10:],plan["confirm"][10:])
                self.assertEqual(plan["attest"][:10],"0xb016f845")

    def setUp(self):
        self.gate=Gate(dict(self.config,rpc="http://127.0.0.1"))
        self.key="f"*64
        self.rows=[(20,"a"*64,4),(26,"b"*64,7),(33,"c"*64,10)]
        self.events=self.rows.copy()
        self.marker=0
        self.gate.call=self.rpc

    def rpc(self,method,params):
        if method=="eth_blockNumber":
            return "0xb"
        if method=="eth_chainId":
            return "0x7a69"
        if method=="eth_getBlockByNumber":
            return {"number":"0xa","hash":"0x"+word(self.marker)}
        if method=="eth_getLogs":
            f,=params
            self.assertEqual(f["toBlock"],"0xa")
            self.assertEqual(f["topics"][1],"0x"+self.key)
            return [{"address":self.config["contract"],"topics":f["topics"],
                     "blockNumber":hex(h),"data":"0x"+word(i)+d} for i,d,h in self.events]
        self.fail(method)

    def test_complete(self):
        self.assertEqual(self.gate.reconcile({self.key:self.rows}),10)

    def test_missing_middle_and_tail(self):
        for rows in (self.rows[::2],self.rows[:-1],[],self.rows[::-1]):
            with self.assertRaises(RuleError):
                self.gate.reconcile({self.key:rows})

    def test_extra_chain_confirmation(self):
        self.events.append((35,"d"*64,10))
        with self.assertRaises(RuleError):
            self.gate.reconcile({self.key:self.rows})

    def test_ignore_no_missing_rpc_data(self):
        self.gate.call=lambda m,p: None if m=="eth_getLogs" else self.rpc(m,p)
        with self.assertRaises(RuleError):
            self.gate.reconcile({self.key:[]})

    def test_changed_block(self):
        def changed(method,params):
            if method=="eth_getLogs":
                self.marker+=1
            return self.rpc(method,params)
        self.gate.call=changed
        with self.assertRaisesRegex(RuleError,"Block changed"):
            self.gate.reconcile({self.key:self.rows})
