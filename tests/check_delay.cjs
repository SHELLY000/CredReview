// SPDX-License-Identifier: MIT
// Node smoke test for data and event handlers. Does not exercise browser layout.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(process.argv[2],"utf8");
const nodes={};
for(const [,id] of html.matchAll(/\bid="([a-zA-Z]+)"/g)){
  nodes[id]={value:"",add(){},querySelectorAll(){return buttons},querySelector(){return {focus(){}}}};
}
const buttons=[1,10,40,80,120,180].map(lag=>({dataset:{lag}}));
nodes.scenario.value="shift_four";nodes.seed.value="all";
let saved,download;
const env={document:{documentElement:{},getElementById:id=>nodes[id],
  createElement:()=>({click(){download=this.download;}})},
  Option:function(){},Blob:class{constructor([x]){saved=x}},
  URL:{createObjectURL:()=>"",revokeObjectURL(){}},setTimeout:f=>f()};
vm.createContext(env);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],env);
assert(nodes.gain.textContent.includes("+119"));
assert(nodes.caption.textContent.includes("255"));
const rows=vm.runInContext('records',env);
let n=0;
for(const lang of ["zh-CN","en"]){
  if(lang==="en")nodes.language.onclick();
  assert.equal(env.document.documentElement.lang,lang);
  for(const s of ["shift_four","stable_four"]){
    nodes.scenario.value=s;nodes.scenario.onchange();
    for(const seed of ["all",...Array.from({length:12},(_,i)=>String(i+12))]){
      nodes.seed.value=seed;nodes.seed.onchange();
      for(const btn of buttons){
        btn.onclick();
        const ds=btn.dataset.lag;
        const match=rows.filter(r=>r.scenario===s&&r.seed===seed&&r.lag===String(ds));
        assert.equal(match.length,2);
        const gain=match[1].correct-match[0].correct;
        assert(nodes.gain.textContent.endsWith((gain>0?"+":"")+gain+(lang==="en"?"":" 例")));
        for(const row of match){
          assert(nodes.tbody.innerHTML.includes("<td>"+row.correct+"</td><td>"+row.wrong+"</td><td>"+row.unresolved+"</td>"));
        }
        assert.equal((nodes.cards.innerHTML.match(/aria-pressed="true"/g)||[]).length,1);
        if(s==="shift_four"&&ds===180)assert(nodes.timing.textContent.includes("360"));
        n++;
      }
      nodes.save.onclick();
      assert.equal(saved.trim().split("\n").length,13);
      assert.equal(download,"CredReview_"+s+"_"+seed+".csv");
    }
  }
}
assert.equal(n,312);
console.log("Checked 312 bilingual selections and 52 CSV downloads with a minimal DOM.");
