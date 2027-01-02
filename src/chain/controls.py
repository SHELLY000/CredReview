# SPDX-License-Identifier: MIT
"""Synthetic, loopback-only control study. Run via controls.cjs."""
import argparse
import base64
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from credreview.core import RuleError
from credreview.evidence import rpc_client, save_json
from credreview.gate import Gate, verify_witnesses
from exercise import exercise

ROLES = ('submit', 'review', 'confirm')


class Wallets:
    def __init__(self, stack, rpc):
        self.rpc = rpc
        self.children = {}
        self.keys = {}
        for role in ROLES:
            child = stack.enter_context(subprocess.Popen(
                ['node', str(Path(__file__).with_name('signer.cjs')), role],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf8'))
            stack.callback(child.stdin.close)
            hello = json.loads(child.stdout.readline())
            assert hello['role'] == role
            self.children[hello['address']] = child
            self.keys[role] = base64.urlsafe_b64decode(hello['key']+'=').hex()
        self.actors = list(self.children)
        assert len(self.actors) == len(set(self.keys.values())) == 3
        assert len({c.pid for c in self.children.values()}) == 3

    def request(self, actor, message):
        child = self.children[actor]
        print(json.dumps(message), file=child.stdin, flush=True)
        return json.loads(child.stdout.readline())

    def send(self, actor, data):
        raw = self.request(actor, {'data':data})
        if not raw:
            raise ValueError('Wrong method for signer')
        return self.rpc('eth_sendRawTransaction', [raw])


def deploy(art, url, wallets):
    rpc = wallets.rpc
    funder, = rpc('eth_accounts', [])
    assert funder not in wallets.actors
    for address in wallets.actors:
        tx = rpc('eth_sendTransaction', [dict(to=address, value=hex(100*10**18), **{'from':funder})])
        assert rpc('eth_getTransactionReceipt',[tx])['status'] == '0x1'

    def create(actors):
        data = '0x' + art['bytecode'] + ''.join(a[2:].zfill(64) for a in actors)
        tx = rpc('eth_sendTransaction', [{'from':funder, 'gas':'0x580000', 'data':data}])
        return rpc('eth_getTransactionReceipt', [tx])

    a, b, c = wallets.actors
    for invalid in [[a,a,c], [a,b,b], [a,b,a], [a,'0x'+'0'*40,c]]:
        assert create(invalid)['status'] == '0x0'
    receipt = create(wallets.actors)
    assert receipt['status'] == '0x1'
    target = receipt['contractAddress']
    code = rpc('eth_getCode',[target,'latest'])
    for actor in wallets.actors:
        assert wallets.request(actor, {'bind':target}) is True
    return dict(chain=31337, rpc=url, contract=target, depth=2, participants=wallets.actors,
                runtime_sha256=hashlib.sha256(bytes.fromhex(code[2:])).hexdigest()), int(receipt['gasUsed'],16)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('port',type=int)
    parser.add_argument('--out',type=Path,default=Path('control-output'))
    parser.add_argument('--study',action='store_true')
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False,parents=True)
    art = json.load(sys.stdin)
    assert set(art['selectors'].values()) >= {'325ebc11','c22c9af8','b016f845','aca936c9',
                                            '75b03455','6c4470fb','728b0b44'}
    url = f'http://127.0.0.1:{args.port}'
    rpc = rpc_client(url)
    node = rpc('web3_clientVersion',[])
    if not node.startswith('Ganache/') or rpc('eth_chainId',[]) != '0x7a69':
        raise RuntimeError('Disposable local Ganache only')
    with ExitStack() as stack:
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        wallets = Wallets(stack,rpc)
        config, deploy_gas = deploy(art,url,wallets)
        report, ledger = exercise(tmp, config, wallets)
        gate = Gate(config)
        assert verify_witnesses(ledger['events'],gate,reconcile=True)==3
        try:
            verify_witnesses(ledger['events'],Gate(dict(config, participants=wallets.actors[::-1])))
        except RuleError:
            pass
        else:
            raise AssertionError('Reordered role binding accepted')
        # Also test deployed immutable roles independently of the ledger-side pin.
        from credreview.gate import instructions
        opening = next(e for e in ledger['events'] if e['type']=='batch_opened')
        try:
            Gate(dict(config, participants=wallets.actors[::-1])).verify(instructions(opening))
        except RuleError as exc:
            assert 'role assignment' in str(exc)
        else:
            raise AssertionError('Reordered roles accepted by RPC verifier')
        report.update(deployment_gas=deploy_gas, rejected_constructors=4,
                      log_public_keys=wallets.keys, signers=list(ROLES), node=art['node'],
                      ganache=node, solc=art['solc'], python=platform.python_version(),
                      system=platform.system(), machine=platform.machine())
        save_json(args.out/'gate-run.json',report)
        save_json(args.out/'gate-ledger.json',ledger)
        print('Local exercise:',sum(t['accepted'] for t in report['transactions']),
              'accepted of',len(report['transactions']),'transactions. All three registrations replayed.',flush=True)
        if args.study:
            from benchmark import study
            study(tmp,args.out,ledger,gate,wallets)


if __name__ == '__main__':
    main()
