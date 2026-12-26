// SPDX-License-Identifier: MIT
const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(process.argv[2],"utf8");
const nodes={};for(const [,id] of html.matchAll(/\bid="([a-z]+)"/g)){
 nodes[id]={value:"",replaceChildren(...items){this.options=items;this.value=items[0].value;}};
}
if(process.argv.includes("--fallback")){
 for(const node of Object.values(nodes)){
   node.append=node.replaceChildren;
   delete node.replaceChildren;
 }
}
let downloaded;
const env={document:{documentElement:{},getElementById:id=>nodes[id],createElement:()=>({click(){downloaded=this.download;}})},navigator:{language:"en"},Option:function(text,value){return {text,value}},Blob,URL,setTimeout:fn=>fn()};
vm.createContext(env);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],env);
assert.equal(nodes.count.textContent,255);
assert(nodes.summary.textContent.includes("+119"));
nodes.lang.onclick();assert.equal(env.document.documentElement.lang,"zh-CN");
let n=0;
for (const g of nodes.set.options){
 nodes.set.value=g.value;nodes.set.onchange();
 for (const setting of nodes.setting.options)for(const cohort of nodes.cohort.options)for(const seed of nodes.seed.options){
  nodes.setting.value=setting.value;nodes.cohort.value=cohort.value;nodes.seed.value=seed.value;
  nodes.seed.onchange();assert(nodes.count.textContent>0);assert.equal(nodes.rows.innerHTML.split("<tr>").length,8);
  nodes.cost.value="0.70";nodes.cost.oninput();assert(!/NaN|undefined|Infinity/.test(nodes.rows.innerHTML));
  nodes.download.onclick();assert(downloaded.endsWith(".csv"));n++;
 }
}
nodes.reset.onclick();assert.equal(nodes.count.textContent,255);assert.equal(nodes.cost.value,"0.25");
console.log(n,"selections, report rendering logic, language, cost, reset and CSV naming passed in a Node DOM stub.");
