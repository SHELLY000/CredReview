# SPDX-License-Identifier: MIT
"""Build the standalone viewer from the exported control study."""
import json,csv,sys
from pathlib import Path
from statistics import median

p=Path(sys.argv[1]) if len(sys.argv)>1 else Path('reproduction/controls')
checks=json.loads((p/'checks.json').read_bytes())
with (p/'trials.csv').open(encoding='utf8') as f:
    rows=list(csv.DictReader(f))
data=[]
for n in (1,4,12):
    def mid(mode,field):
        return median(float(r[field]) for r in rows if r['mode']==mode and int(r['cases'])==n)
    data.append([n]+[round(mid(mode,'ms'),2) for mode in ('sqlite','signed','evm')]+[int(mid('evm','gas'))])
template="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CredReview · Approval records / 授信审批记录</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:990px;background:#eef3f5;color:#173749;font:17px/1.44 Arial,"Microsoft Yahei",sans-serif;padding:18px}button{font:inherit;cursor:pointer;padding:6px 13px;border:1px solid #91aab5;border-radius:6px;background:white;color:#173749}
header,nav,.flow,.row{display:flex;align-items:center;gap:9px}header{justify-content:space-between;color:#12675f;font-size:16px;font-weight:bold;margin:0 0 14px}
article{background:white;border:1px solid #c8d7df;border-radius:12px;padding:20px 26px;margin-bottom:18px}h1,h2{line-height:1.22;margin:0 0 13px;font-size:25px}
nav{flex-wrap:wrap;font-size:16px}button[aria-pressed=true]{background:#173c53;color:white;border-color:#173c53}
.flow{margin:15px 0}.step{flex:1;text-align:center;background:#e3f1ef;border:1px solid #91b7b2;padding:8px;border-radius:6px;font-weight:bold}.off{background:#fcf1e6;color:#954712;border:1px dashed #a65219}
.row{padding:6px 9px;border-top:1px solid #d4dee2;justify-content:space-between}.row b{color:#006759;white-space:nowrap}.row .warn{color:#984718}
p{margin:11px 0 0}#note{background:#eff5f8;padding:10px 13px;border-left:4px solid #47768e}table{border-collapse:collapse;width:100%;text-align:right;font-variant-numeric:tabular-nums}td,th{padding:7px;border-bottom:1px solid #cbd9e0}th{color:#17615c}.table{overflow:auto}
@media(max-width:700px){body{padding:8px;font-size:14px}article{padding:13px}nav{font-size:14px}.flow{flex-direction:column}.step{width:100%}.flow i{display:none}h1,h2{font-size:20px}}
</style>
<header>CredReview &nbsp; / &nbsp; v0.7.0 <span id="lab"></span><button id="lang">中文</button></header>
<article id="case"><h1></h1><nav></nav><div class="flow"></div><div id="grid" aria-live="polite"></div><p id="note"></p></article>
<article><h2></h2><div class="table"><table></table></div><p id="source"></p></article>
<script>
const results=RESULTS, times=TIMES;
let zh=false,sel=2;
const t=(a,b)=>zh?b:a, q=s=>document.querySelector(s);
const add=(e,tag,v,c)=>{let x=document.createElement(tag);x.textContent=v;x.className=c||'';e.append(x);return x};
q('#lang').onclick=()=>{zh=!zh;render()};
function render(){
 document.documentElement.lang=zh?'zh-CN':'en';
 q('#lang').textContent=t('中文','English');q('#lab').textContent=t('Recorded experiment','存档实验');
 q('h1').textContent=t('Can the auditor detect an incomplete approval history?','审批记录少了一笔，审计人员能发现吗？');
 const nav=q('nav'),flow=q('.flow'),grid=q('#grid');nav.replaceChildren();flow.replaceChildren();grid.replaceChildren();
 t(['Original','Edit digest','Omit middle','Omit last','Duplicate'],['完整记录','改动摘要','漏掉中间一笔','漏掉最后一笔','重复一笔']).forEach((name,i)=>{
 let b=add(nav,'button',name);b.setAttribute('aria-pressed',i===sel);b.onclick=()=>{sel=i;render();qAll()[i].focus()}});
 const qAll=()=>nav.querySelectorAll('button');
 t(['21 · Original priority','27 · Correction','34 · Policy update'],['21 · 首次登记','27 · 更正登记','34 · 修订规则']).forEach((name,i)=>{
 if(i)add(flow,'i','→');const changed=sel===4&&i===0||sel===3&&i===2||[1,2].includes(sel)&&i===1;
 add(flow,'div',name+(changed?' · '+t(['','edited','missing','missing','twice'],['','已改','缺失','缺失','重复'])[sel]:''),changed?'step off':'step')});
 const names=t(['SQLite with sequence checks','Signed log alone','Signed log with a retained head','Blockchain receipts and latest state','Blockchain with event reconciliation'],['SQLite 顺序检查','仅检查签名日志','签名日志与另存的末端摘要核对','链上凭证与最新状态核验','链上凭证与全部确认事件对账']);
 ['sqlite','signed_only','signed_with_head','evm_receipts_and_latest','evm'].forEach((key,i)=>{
 const r=add(grid,'div','','row');add(r,'span',names[i]);const ok=results[key][sel];add(r,'b',ok?(sel?t('Missed','未发现'):t('Accepted','通过')):t('Detected','已发现'),ok&&sel?'warn':'')});
 q('#note').textContent=t(['All five checks accepted the original sequence.','An edited digest can leave the sequence intact.','The latest approval still matches. Comparing all confirmation events reveals the missing correction.','A signed prefix can still verify. A separately retained head reveals the missing last entry.','A repeated revision violates the increasing sequence rule.'],['五种核验均接受原始记录。','改动摘要后，记录的先后顺序仍可保持不变。','最新审批仍与链上一致。逐条比对确认事件，才能从链上发现漏掉的更正记录。','截短的日志仍可通过签名核验。另存的末端摘要可以揭示缺失的最后一条。','重复的修订号违反了序号严格递增的要求。'])[sel];
 q('h2').textContent=t('Local write and verification time (ms)','本地写入与核验耗时（毫秒）');
 let table=q('table');table.replaceChildren();
 [t(['Cases','SQLite','Signed log','Ganache','Gas used'],['案例数','SQLite','签名日志','本地区块链','Gas 用量']),...times].forEach((row,i)=>{let tr=add(table,'tr','');row.forEach(v=>add(tr,i?'td':'th',typeof v==='number'?v.toLocaleString('en-US'):v))});
 q('#source').textContent=t('Medians of three runs per size. Each copy contains three approvals. The local chain used ten transactions per copy. Selecting a scenario displays archived checks on the receipt list. No live calls are made.','每组运行三次，表中为中位数。每份合成案例有三次审批，本地链执行十笔交易。切换场景展示存档的凭证列表核验结果，页面不会连接区块链。');
}render()
</script></html>"""
(p/'report.html').write_text(template.replace("RESULTS",json.dumps(checks['accepted'])).replace('TIMES',json.dumps(data)),encoding='utf8')
