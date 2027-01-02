// SPDX-License-Identifier: MIT
// Test fixture only. Each child creates its own ephemeral wallet and log key.
// There is no network listener, seed input, key export or general signing API.
const {Wallet} = require('ethers');
const crypto = require('node:crypto');
const readline = require('node:readline');
const allowed = {submit:['0x325ebc11','0xc22c9af8'], review:['0xb016f845'], confirm:['0xaca936c9']};
const role = process.argv[2];
if (!Object.hasOwn(allowed,role)) throw Error('Unknown role');
const wallet = Wallet.createRandom();
const pair = crypto.generateKeyPairSync('ed25519');
let target, nonce = 0;
function respond(value) { console.log(JSON.stringify(value)); }
respond({role,address:wallet.address.toLowerCase(),key:pair.publicKey.export({format:'jwk'}).x});
async function main() {
  for await (const line of readline.createInterface({input:process.stdin})) {
    const m = JSON.parse(line);
    if (!target && /^0x[a-f0-9]{40}$/.test(m.bind)) {
      target = m.bind; respond(true); continue;
    }
    if (!target) throw Error('Unbound signer');
    if (m.log && /^[a-f0-9]{64}$/.test(m.log)) {
      const bytes = Buffer.from('CredReview-log-v1/'+role+'/'+m.log);
      respond(crypto.sign(null,bytes,pair.privateKey).toString('hex'));
      continue;
    }
    if (!/^0x[0-9a-f]+$/.test(m.data) || !allowed[role].includes(m.data.slice(0,10))) {
      respond(false); continue;
    }
    respond(await wallet.signTransaction({type:0,chainId:31337,nonce:nonce++,to:target,
      gasLimit:4500000,gasPrice:2000000000n,value:0,data:m.data}));
  }
}
main().catch(err=>{console.error(err.message);process.exitCode=1;});
