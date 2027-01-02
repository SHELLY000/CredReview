// SPDX-License-Identifier: MIT
// Disposable Ganache. Its single unlocked account is never an approver.
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const solc = require('solc');
const source = fs.readFileSync(path.join(__dirname, 'SegregatedGate.sol'), 'utf8');
const input = { language: 'Solidity', sources: {'SegregatedGate.sol': {content: source}},
  settings: {evmVersion: 'paris', optimizer: {enabled: true, runs: 200},
    outputSelection: {'*': {'*': ['abi','evm.bytecode.object','evm.methodIdentifiers']}}}};
const result = JSON.parse(solc.compile(JSON.stringify(input)));
for (const m of result.errors || []) if (m.severity === 'error') throw Error(m.formattedMessage);
const contract = result.contracts['SegregatedGate.sol'].SegregatedGate;
async function run() {
  if (process.argv[2] === '--compile') return console.log(JSON.stringify(contract, null, 2));
  const server = require('ganache').server({chain:{chainId:31337},logging:{quiet:true},
    wallet:{totalAccounts:1}, miner:{instamine:'eager'}});
  await server.listen(0,'127.0.0.1');
  try {
    const child = spawn(process.env.PYTHON || 'python',
      [path.join(__dirname,'controls.py'), String(server.address().port), ...process.argv.slice(2)],
      {cwd:path.resolve(__dirname,'../..'),stdio:['pipe','inherit','inherit']});
    child.stdin.end(JSON.stringify({bytecode:contract.evm.bytecode.object, node:process.version,
      solc:solc.version(), selectors:contract.evm.methodIdentifiers}));
    process.exitCode = await new Promise((resolve,reject)=>{
      child.on('error',reject); child.on('close',n=>resolve(n??1));
    });
  } finally { await server.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
