// SPDX-License-Identifier: MIT
// Disposable, synthetic test only. The server uses fresh throwaway accounts.
const ganache = require('ganache'), path = require('node:path');
const {spawn} = require('node:child_process');
const {createHash} = require('node:crypto');
const contract = require('./compile.cjs');
const server = ganache.server({chain:{chainId:31337}, logging:{quiet:true},wallet:{totalAccounts:3}});
const rpc = (method,...params)=>server.provider.request({method,params});
async function main(){
  await server.listen(0,'127.0.0.1');
  try {
    const [first,second]=await rpc('eth_accounts');
    const data='0x'+contract.evm.bytecode.object + [first,second].map(a=>a.slice(2).padStart(64,'0')).join('');
    const tx=await rpc('eth_sendTransaction',{from:first,gas:'0x580000',data});
    const receipt=await rpc('eth_getTransactionReceipt',tx);
    if(receipt.status!=='0x1')throw Error('Deployment failed');
    const address=receipt.contractAddress;
    const code=await rpc('eth_getCode',address,'latest');
    const conf={rpc:'http://127.0.0.1:'+server.address().port, chain:31337,contract:address,depth:2,
      runtime_sha256:createHash('sha256').update(Buffer.from(code.slice(2),'hex')).digest('hex')};
    const child=spawn(process.env.PYTHON||'python',[path.join(__dirname,'exercise.py'),JSON.stringify(conf),...process.argv.slice(2)],
      {cwd:path.join(__dirname,'..','..'),stdio:'inherit'});
    process.exitCode=await new Promise((resolve,reject)=>{
      child.on('error',reject);child.on('close',n=>resolve(n??1));
    });
  } finally {await server.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
