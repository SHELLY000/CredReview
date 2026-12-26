/* Run only on the bundled, generated minutes.html in a browser console.
   No network, local writes or navigation. The checks restore the initial UI. */
(() => {
  const el = id => document.getElementById(id);
  const expect = (ok, tag) => { if (!ok) throw new Error(tag); };
  const counts = {
    "": [56,5,4,10,6,2,1,2,0], EXIM: [46,5,4,10,0,0,0,2,0],
    SD: [1,0,0,0,0,1,0,0,0], UT: [4,0,0,0,4,1,0,0,0], WI: [5,0,0,0,2,0,1,0,0]
  };
  const keys = ["all","split","caution","link","none","negative","failed","nonvoter","mismatch"];
  let tests=0;
  const select = (id, value) => {
    el(id).value = value;
    el(id).dispatchEvent(new Event(id==="query"?"input":"change"));
    expect(el(id).value===value, id+" value");
  };
  el("clear").click();
  for (let i=0;i<2;i++){
    for (const body of Object.keys(counts)){
      select("org",body);
      keys.forEach((key,index)=>{
        select("filter",key);
        const n=counts[body][index];
        expect(el("body").querySelectorAll("td:first-child b").length===n,body+" "+key);
        expect(el("body").querySelectorAll("a").length===n,"source links");
        expect(el("download").disabled===(n===0),"download state");
        tests++;
      });
    }
    el("clear").click();
    select("query","ap089416xx");
    expect(el("body").querySelectorAll("tr").length===2,"case-insensitive search");
    const before=document.documentElement.lang;
    el("lang").click();
    expect(document.documentElement.lang!==before,"switch language");
    expect(el("body").querySelectorAll("tr").length===2,"retain search");
    el("clear").click();
  }
  expect(el("body").querySelectorAll("tr").length===56,"reset");
  return "REPORT_UI_OK "+tests+" filter combinations, search, language and reset";
})()
