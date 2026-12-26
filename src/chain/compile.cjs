// SPDX-License-Identifier: MIT
const fs = require('node:fs'), path = require('node:path'), solc = require('solc');
const source = fs.readFileSync(path.join(__dirname, 'ReviewGate.sol'), 'utf8');
const input = {language: 'Solidity', sources:{'ReviewGate.sol':{content:source}},
  settings:{evmVersion:'paris',optimizer:{enabled:true, runs:200},
    outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.methodIdentifiers']}}}};
const result = JSON.parse(solc.compile(JSON.stringify(input)));
for (const m of result.errors || []) if (m.severity === 'error') throw Error(m.formattedMessage);
const contract = result.contracts['ReviewGate.sol'].ReviewGate;
if (require.main === module) console.log(JSON.stringify(contract, null, 2));
module.exports = contract;
