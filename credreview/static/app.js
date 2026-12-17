"use strict";

const root = document.getElementById("app");
const ui = { user: null, page: "batches", selected: null, message: "", error: false, accounts: [], batch: null };
const ROLE = { admin: "管理员", analyst: "授信经办", reviewer: "审批委员", auditor: "独立复核" };
const PHASE = { voting: "独立表决", review: "待独立复核", authorised: "待登记", released: "已登记", cancelled: "已取消" };
const DATA = { "internal-pseudonymous": "内部脱敏", "public-historical": "公开历史", synthetic: "模拟" };
const FINDING = { supported: "证据支持", minor_error: "轻微错误", material_error: "重大错误", indeterminate: "证据不足" };
const PAY = { performing: "履约正常", late: "逾期", default: "违约", unknown: "未知" };
const ACTION = { uphold: "维持排序", correct: "更正排序", withhold: "暂缓分配" };
const INTEGRITY = { integrity_proposed: "提出正式认定", integrity_confirmed: "第二人确认", integrity_restore_proposed: "提出恢复", integrity_restored: "第二人确认恢复" };
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = value => String(value ?? "").replace(/[&<>"']/g, symbol => ESC[symbol]);
const opts = (options, current = "") => Object.entries(options)
  .map(([key, label]) => `<option value="${esc(key)}"${key === current ? " selected" : ""}>${esc(label)}</option>`).join("");
const named = id => document.getElementById(id);
const status = (text, kind = "") => `<span class="status ${esc(kind)}">${esc(text)}</span>`;
const money = (value, currency) => `${(value / 100).toLocaleString("zh-CN", {minimumFractionDigits: 2, maximumFractionDigits: 2})} ${esc(currency)}`;
const field = (label, name, attrs = "") => `<label>${label}<input name="${name}" ${attrs}></label>`;
const select = (label, name, values, selected = "") => `<label>${label}<select name="${name}">${opts(values, selected)}</select></label>`;
const note = (label = "说明理由", name = "reason") => `<label>${label}<textarea name="${name}" minlength="5" maxlength="2000" required></textarea></label>`;
const source = (label = "证据或登记编号") => field(label, "reference", 'required maxlength="400"');
const submit = text => `<div class="actions"><button class="primary" type="submit">${text}</button></div>`;
const fraction = (raw, places = 3) => {
  const [n, d = 1] = String(raw).split("/");
  return (Number(n) / Number(d)).toFixed(places);
};
const table = (headers, rows) => `<div class="tablewrap"><table><thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(row => `<tr>${row.map(col => `<td>${col}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const form = (id, contents) => `<form id="${id}">${contents}</form>`;
const card = (title, contents) => `<section class="card"><h2>${title}</h2>${contents}</section>`;

async function api(path, payload) {
  const headers = { Accept: "application/json" };
  if (payload !== undefined) {
    headers["Content-Type"] = "application/json";
    if (ui.user) headers["X-CredReview-CSRF"] = ui.user.csrf;
  }
  const response = await fetch(`/api${path}`, { method: payload === undefined ? "GET" : "POST", headers,
    body: payload === undefined ? undefined : JSON.stringify(payload) });
  let data;
  try { data = await response.json(); } catch { throw new Error("服务暂时不可用，请刷新重试。"); }
  if (!response.ok) {
    if (response.status === 401 && ui.user) {
      ui.user = null;
      loginScreen();
    }
    throw new Error(data.error || "操作失败。");
  }
  return data;
}

function showMessage(text, error = false) {
  ui.message = text;
  ui.error = error;
  const box = named("message");
  if (box) {
    box.textContent = text;
    box.hidden = !text;
    box.className = error ? "message error" : "message";
    box.setAttribute("role", error ? "alert" : "status");
  }
}

function register(id, callback) {
  const node = named(id);
  if (!node) return;
  node.addEventListener("submit", async event => {
    event.preventDefault();
    const button = node.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    try {
      const data = Object.fromEntries(new FormData(node));
      if (data.attachment?.name) {
        if (!window.crypto?.subtle) throw Error("请在本机或 HTTPS 下计算材料摘要。");
        if (data.attachment.size > 64*1024*1024) throw Error("请选择不超过 64 MB 的文件。");
        const digest = await crypto.subtle.digest("SHA-256", await data.attachment.arrayBuffer());
        data.file_sha256 = Array.from(new Uint8Array(digest), n=>n.toString(16).padStart(2,"0")).join("");
      }
      delete data.attachment;
      await callback(data, node);
    } catch (error) {
      showMessage(error.message, true);
    } finally {
      if (button) button.disabled = false;
    }
  });
}

function messageMarkup() {
  return `<div id="message" ${ui.message ? "" : "hidden"} class="${ui.error ? "message error" : "message"}" role="status">${esc(ui.message)}</div>`;
}

function frame(contents, login = false) {
  const u = ui.user;
  root.innerHTML = `<header><div class="bar"><div class="brand">CredReview v0.2.1 <em>授信审批复核</em></div>
    ${u ? `<div class="user"><span>${esc(u.name)} · ${ROLE[u.role]}</span><button id="logout">退出登录</button></div>` : ""}
    </div></header><main class="${login ? "login" : ""}">${contents}</main>`;
  const logout = named("logout");
  if (logout) logout.onclick = async () => {
    try { await api("/logout", {}); } catch (err) { showMessage(err.message, true); return; }
    Object.assign(ui, {user: null, selected: null, message: "", batch: null, accounts: [], page: "batches"});
    loginScreen();
  };
}

function loginScreen() {
  frame(card("登录审批工作台",
    `${messageMarkup()}${form("login", field("用户名", "username", 'required autocomplete="username"') +
      field("密码", "password", 'type="password" required autocomplete="current-password"') + submit("登录"))}`), true);
  register("login", async data => {
    ui.user = await api("/login", data);
    ui.page = ui.user.role === "admin" ? "users" : "batches";
    showMessage("");
    await render();
  });
}

function navigation() {
  const links = ui.user.role === "admin" ? {users: "账户管理"} : {
    batches: "审批批次", ...(ui.user.role === "auditor" ? {audit: "审计与书面认定"} : {}),
  };
  return `<nav aria-label="主菜单">${Object.entries(links).map(([k, label]) =>
    `<button data-page="${k}" class="${ui.page === k ? "selected" : ""}">${label}</button>`).join("")}</nav>`;
}

async function render() {
  if (!ui.user) { loginScreen(); return; }
  let content;
  if (ui.page === "users") content = await usersPage();
  else if (ui.page === "audit") content = await auditPage();
  else content = await batchesPage();
  frame(navigation() + messageMarkup() + content);
  root.querySelectorAll("[data-page]").forEach(node => node.onclick = async () => {
    ui.page = node.dataset.page;
    showMessage("");
    await safeRender();
  });
  if (ui.page === "users") bindUsers();
  else if (ui.page === "audit") bindAudit();
  else bindBatches();
}

async function safeRender() {
  try { await render(); } catch (err) { showMessage(err.message, true); }
}

async function usersPage() {
  ui.accounts = await api("/users");
  const people = Object.fromEntries(ui.accounts.map(a => [a.name, a.name]));
  return card("账户与职责", table(["用户名", "职责", "状态"], ui.accounts.map(a =>
    [esc(a.name), ROLE[a.role], a.active ? "启用" : "停用"]))) +
    card("新增账户", form("createUser", `<div class="formgrid">${field("用户名", "username", 'required pattern="[A-Za-z0-9][A-Za-z0-9_.-]{0,47}"')}${select("职责", "role", ROLE, "reviewer")}</div>` +
      field("初始密码", "password", 'type="password" required minlength="12" autocomplete="new-password"') + submit("新增"))) +
    card("更换密码或账户状态", `<details><summary>更换密码</summary>${form("passwordUser", select("账户", "username", people) +
      field("新密码", "password", 'type="password" required minlength="12" autocomplete="new-password"') + submit("更换密码"))}</details>
      <details><summary>启用或停用</summary>${form("statusUser", select("账户", "username", people) +
      select("新的状态", "active", {"true":"启用", "false":"停用"}) + submit("保存状态"))}</details>`);
}

function bindUsers() {
  for (const [id, operation] of [["createUser", "create"], ["passwordUser", "password"], ["statusUser", "status"]]) {
    register(id, async data => {
      if (operation === "status") data.active = data.active === "true";
      await api(`/users/${operation}`, data);
      showMessage("账户信息已更新。");
      await render();
    });
  }
}

async function batchesPage() {
  const batches = await api("/batches");
  if (ui.user.role === "analyst") {
    const [accounts, migration] = await Promise.all([api("/users"), api("/migration")]);
    ui.accounts = accounts.filter(account => account.active);
    ui.migrationDomains = migration.domains;
  }
  if (ui.selected === null && batches.length) ui.selected = batches[0].id;
  const list = batches.map(b => `<button class="batch ${b.id === ui.selected ? "active" : ""}" data-batch="${esc(b.id)}">
       <strong>${esc(b.title)}</strong><small>${esc(b.id)} · ${PHASE[b.phase]}</small></button>`).join("");
  const analyst = ui.user.role === "analyst";
  let section;
  ui.batch = null;
  if (ui.selected === "new") section = newBatch();
  else if (ui.selected) {
    ui.batch = await api(`/batches/${encodeURIComponent(ui.selected)}`);
    section = batchView(ui.batch);
  } else section = card("审批批次", `<p class="subtle">${analyst ? "建立一个批次，将两笔或更多可比申请提交独立表决。" : "当前没有可查看的批次。"}</p>`);
  return `<div class="grid"><aside class="card sidebar"><div class="sectionhead"><h2>审批批次</h2>${analyst ? '<button id="newBatch">新建</button>' : ""}</div>
    <div>${list || '<small>暂无记录</small>'}</div></aside><section>${section}</section></div>`;
}

function newBatch() {
  const accounts = ui.accounts.map(a => `<label><input type="checkbox" name="reviewer" value="${esc(a.name)}"> ${esc(a.name)}</label>`).join("");
  return card("新建授信批次", form("createBatch",
    `<div class="formgrid">
      ${field("批次编号", "id", 'required maxlength="48" pattern="[A-Za-z0-9][A-Za-z0-9_.-]{0,47}"')}
      ${field("批次标题", "title", 'required maxlength="120"')}
      ${field("同类决策领域", "domain", 'required value="working-capital" maxlength="48"')}
      ${field("业务规则及版本编号", "policy", 'required maxlength="400"')}
      ${field("额度（货币主单位）", "budget", 'required type="number" step=".01" min=".01" max="1000000000000"')}
      ${field("货币代码", "currency", 'required maxlength="3" value="CNY" pattern="[A-Z]{3}"')}
      ${select("数据来源", "data_class", DATA, "internal-pseudonymous")}
      ${select("表决模式", "mode", {equal:"等权决策，动态权重并行对照", adaptive:"动态权重，用于研究演练"})}
    </div><fieldset><legend>参与审批的委员</legend><div class="checkboxlist">${accounts || "<small>请先由管理员新增委员账户。</small>"}</div></fieldset>
    <label>上传申请 CSV<input id="candidateFile" type="file" accept=".csv,text/csv"></label>
    <label>申请清单<textarea name="candidates" id="candidateText" rows="5" required placeholder="id,score,amount_minor,eligible,source"></textarea></label>
    <small>每行一笔。编号请使用内部代号。分数 0–10000，金额以最小货币单位填写（人民币为分）。eligibility 字段 eligible 用 true 或 false，source 填写可核对的材料编号。每批只分配一个名额。</small>
    <p class="notice" id="migrationOpenNotice" hidden>本机构领域有旧诚信限制待归类。审计员完成双人确认后可开放表决。</p>
    ${submit("冻结输入并开放表决")}`));
}

function parseCsv(text) {
  const rows = [];
  let row = [], item = "", quoted = false, closed = false, line = 1, pending = false;
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < clean.length; i++) {
    const c = clean[i];
    if (quoted) {
      if (c === '"' && clean[i+1] === '"') { item += '"'; i += 1; }
      else if (c === '"') { quoted = false; closed = true; }
      else {
        item += c;
        if (c === "\n") line += 1;
      }
      pending = true;
      continue;
    }
    if (c === "," || c === "\n") {
      row.push(item.trim());
      item = "";
      closed = false;
      pending = true;
      if (c === "\n") {
        if (!row.some(Boolean)) throw new Error(`CSV 第 ${line} 行为空行`);
        rows.push({line, fields: row});
        row = []; line += 1; pending = false;
      }
    } else if (c === '"' && !item && !closed) { quoted = true; pending = true; }
    else if (c === '"' || closed) throw new Error("CSV 引号格式无效。");
    else { item += c; pending = true; }
  }
  if (quoted) throw new Error("CSV 有未闭合的引号。");
  if (pending) {
    row.push(item.trim());
    if (!row.some(Boolean)) throw new Error(`CSV 第 ${line} 行为空行`);
    rows.push({line, fields: row});
  }
  const header = rows.shift();
  if (!header || header.fields.join(",") !== "id,score,amount_minor,eligible,source") {
    throw new Error("CSV 表头应为 id,score,amount_minor,eligible,source。");
  }
  return rows.map(({line: at, fields: parts}) => {
    const [id, score, amount, eligible, source] = parts;
    if (parts.length !== 5 || !/^\d+$/.test(score) || !/^\d+$/.test(amount) ||
        !/^(true|false)$/i.test(eligible)) throw new Error(`CSV 第 ${at} 行格式无效。`);
    return {id, score: Number(score), amount_minor: Number(amount), eligible: eligible.toLowerCase() === "true", source};
  });
}

function minorUnits(raw) {
  if (!/^\d+(\.\d{1,2})?$/.test(raw)) throw new Error("额度最多保留两位小数。");
  const [whole, part = ""] = raw.split(".");
  return Number(whole)*100 + Number(part.padEnd(2, "0"));
}

const attachment = () => '<label>核对材料（可选，仅在本机计算 SHA-256）<input type="file" name="attachment"></label>';
const revisionLabels = {revision_withdrawn:"撤回修订",authorised:"独立复核",challenge:"复核异议",released:"首次登记",revision_proposed:"提出修订",revision_reviewed:"独立复审",revision_registered:"修订登记"};

function governanceView(b, choices, analyst, auditor) {
  let html = "";
  if (b.policy_revision) html += card("本批次适用的新条款", '<p>' + esc(b.policy_revision.clause) +
    '</p><small>此前版本 ' + esc(b.policy_revision.previous) + ' · 修订记录 #' + b.policy_revision.registration + '</small>');
  if (b.gate_plan) {
    const g = b.gate_plan;
    const raw = (title, value) => '<label>' + title + '<textarea readonly rows="2">' + esc(value) + '</textarea></label>';
    html += card("链上双人授权", '<p>网络 ' + esc(b.gate.chain) + ' · 确认深度 ' + esc(b.gate.depth) + '</p>' +
      '<p class="mono">' + esc(b.gate.contract) + '</p>' +
      (g.digest ? '<p>待核对记录 #' + g.seq + '。两位保管人核验材料后分别用自己的钱包发送零金额交易，确认后才能登记。</p>' +
        raw("第一位保管人 · 提交本次摘要", g.propose) + raw("第二位保管人 · 独立确认", g.confirm) :
        b.phase === "voting" ? '<p>第一位保管人核对本批次名单并在链上锁定后，委员方可提交意见。</p>' : "") +
      '<details' + (b.phase === "voting" ? " open" : "") + '><summary>开批交易数据（只发送一次）</summary>' +
      raw("锁定合格选项", g.lock) + '</details>');
  } else if (analyst || auditor) {
    html += '<p class="subtle">本地账本模式 · 本批次未启用链上授权。</p>';
  }
  if (b.rejected_attempts?.length) {
    html += card("未计票的提交", table(["记录","委员","申请","原因"], b.rejected_attempts.map(x =>
      [x.seq,esc(x.actor),esc(x.candidate),"未通过资格或额度校验，不参与评价"])));
  }
  if (b.decision_log?.length) {
    html += card("决定与修订记录", '<details><summary>按发生顺序查看 ' + b.decision_log.length + ' 条记录</summary>' +
      b.decision_log.map(x => '<article class="record"><strong>#' + x.seq + ' · ' +
        revisionLabels[x.event] + (x.kind === "policy" ? " · 规则" : "") +
        (x.approve == null ? "" : x.approve ? " · 同意" : " · 驳回") + ' · ' + esc(x.actor) +
        '</strong><small>' + esc(x.time) + '</small><p>' +
        [x.topic,x.policy,x.clause,x.candidate,x.reason,x.reference].filter(Boolean).map(esc).join(" · ") + '</p>' +
        (x.file_sha256 ? '<small>材料 SHA-256 · ' + esc(x.file_sha256) + '</small>' : "") +
        (x.witness ? '<small>链上确认区块 ' + x.witness.confirmed_at + ' · 摘要 ' + esc(x.witness.digest) + '</small>' : "") +
        '</article>').join("") + '</details>');
  }
  if (!b.release || !(analyst || auditor)) return html;
  if (b.policy_signals?.length) html += card("建议复查现行规则", b.policy_signals.map(x =>
    '<p>“' + esc(x.topic) + '”在 ' + x.count + ' 个不同批次得到独立评价支持。请核对这些案件的可比性，系统不会自动修改规则。</p>').join(""));
  if (b.retired_by) html += '<p class="notice">后续批次请使用 ' + esc(b.retired_by) + '。本案仍保留开批时的规则。</p>';
  const pending = b.pending_revision;
  const pool = b.staffing;
  const noPair = pool.pair_required && pool.assessors.length < 2;
  const shortage = noPair || (!pending?.approval && !pool.reviewers.length) ||
    (pending?.kind === "decision" && pending.approval && !pool.ready);
  const staffingNote = shortage ?
    '<p class="notice">当前可用人手不足。请管理员在“账户管理”新增或恢复独立审计员，再刷新本案。已批准的更正还需原复审人处于启用状态。</p>' : "";
  if (!pending || pending.kind === "decision") {
    html += card("同案回避与改派", '<p>可复审本案更正　' +
      (pending?.approval ? esc(pending.approval.actor) + '（已办理）' : esc(pool.reviewers.join("、")) || "暂无") +
      '</p><p>可办理委员评价　' + (pool.pair_required ? esc(pool.assessors.join("、")) || "暂无" : "本批无需评价") +
      '</p><small>复审授信更正与评价委员须由不同人员办理。有有效票时须保留两人办理评价纠错。请将本批编号交给符合条件的人员独立登录。</small>' +
      staffingNote + '<div class="actions"><button id="handoff" type="button">退出并切换经办账号</button></div>');
  }
  if (!pending) {
    const common = field("新情况或共同主题（自行填写）","topic",'required maxlength="120"') +
      note("此前遗漏了什么，为什么需要更改？") + source("补充材料编号") + attachment() + submit("提交独立复审");
    const next = Object.fromEntries(Object.entries({"":"暂缓分配",...choices}).filter(([k])=>(k||null)!==b.effective.candidate));
    html += card("登记后纠错", '<p>旧决定和理由始终保留。更正仅更新本工作台的记录，评委评价另行复核。</p>' +
      (pool.reviewers.length ? '<details><summary>更正本案决定</summary>' + form("changeDecision",select("拟更正为","candidate",next) + common) + '</details>' : "") +
      (b.retired_by ? "" : '<details><summary>提出以后适用的新规则</summary>' + form("changePolicy",
        field("新规则版本编号","policy",'required maxlength="400"') + note("新条款全文","clause") + common) + '</details>'));
  } else {
    const independent = auditor && (pending.kind === "decision" ? pool.reviewers.includes(ui.user.name)
      : ![pending.actor,b.effective.auditor,b.authorisation.actor].includes(ui.user.name));
    const target = pending.kind === "policy" ? pending.policy + " · " + pending.clause : (pending.candidate ?? "暂缓分配");
    const control = pending.approval && pending.kind === "decision" && !pool.ready ? "暂停登记，请先补足可用人手。"
      : pending.approval ? (analyst ? form("register-revision",source("修订登记编号（本案内不得重复）") + submit("登记已确认的修订")) : "已复审，等待经办登记。")
      : independent ? form("review-revision",select("独立结论","approve",{"":"请选择","true":"同意","false":"驳回"}) +
        note("独立核实的理由") + source("独立证据编号") + attachment() + submit("签发修订复审结论"))
      : "等待未参与提案及原决定的审计员复审。";
    if (pending.actor === ui.user.name) html += card("撤回提案", '<details><summary>撤回且保留记录</summary>' +
      form("withdraw-revision",note("撤回理由") + source() + submit("撤回本次修订")) + '</details>');
    html += card("修订待处理 · #" + pending.seq, '<p><strong>' + esc(target) + '</strong></p><p>' +
      [pending.actor,pending.topic,pending.reason,pending.reference].map(esc).join(" · ") + '</p>' + control);
  }
  return html;
}

function batchView(b) {
  const analyst = ui.user.role === "analyst";
  const auditor = ui.user.role === "auditor";
  const reviewer = ui.user.role === "reviewer";
  const eligible = b.candidates.filter(c => c.eligible && c.amount_minor <= b.budget_minor);
  const choices = Object.fromEntries(eligible.map(c => [c.id, `${c.id}（${c.score}）`]));
  const candidates = table(["申请编号", "评分", "申请额度", "基准", "材料编号"], b.candidates.map(c => [
    `<span class="mono">${esc(c.id)}</span>`, esc(c.score), money(c.amount_minor, b.currency),
    b.baseline.includes(c.id) ? status("基准优先", "base") : eligible.includes(c) ? "可比较" : "不符合条件",
    esc(c.source)
  ]));
  const top = `<section class="card"><div class="sectionhead"><div><h1>${esc(b.title)}</h1>
    <p class="subtle"><span class="mono">${esc(b.id)}</span> · ${DATA[b.data_class]} · ${esc(b.domain)}</p></div>${status(PHASE[b.phase], b.phase)}</div>
    <div class="overview"><div><small>可分配额度</small><strong>${money(b.budget_minor,b.currency)}</strong></div>
    <div><small>基准优先项</small><strong>${esc(b.baseline.join("、"))}</strong></div>
    <div><small>当前安排</small><strong>${esc(b.effective ? (b.effective.candidate ?? "未分配") : b.authorisation ? (b.authorisation.candidate ?? "暂缓") : (b.tallies?.proposed ?? "未确定"))}</strong></div></div>
    <p class="subtle">适用规则 ${esc(b.policy)} · ${b.mode === "equal" ? "等权表决" : "动态权重演练"}</p>${candidates}</section>`;
  const own = b.votes[ui.user.name];
  const exceptionNotice = `<div class="notice" id="exceptionNotice" hidden>该申请偏离评分排序。请说明差别并登记可复核的证据编号。</div>`;
  let sections = governanceView(b, choices, analyst, auditor);
  if (reviewer && b.phase === "voting") {
    const ballotChoices = {...choices};
    if (b.tally_rule) {
      for (const c of b.candidates) {
        if (!eligible.includes(c)) ballotChoices[c.id] = c.id + "（不符合硬约束，提交将被拒收）";
      }
    }
    sections += card(own ? "修改已提交意见" : "独立提交审批意见", form("ballot",
      select("拟优先申请", "candidate", {"":"回避本案", ...ballotChoices}, own?.candidate ?? b.baseline[0]) +
      exceptionNotice + note("具名说明或回避理由") +
      field("支持证据编号（偏离基准时必填）", "reference", 'maxlength="400"') +
      attachment() + submit(own ? "保存新版本" : "提交签认")));
  }
  if (analyst && b.phase === "voting") {
    sections += card("表决进度", `<p>已回应 ${b.response_count} / ${b.reviewers.length} 位委员</p>
     <p class="subtle">${b.tally_rule ? "每人须投票、回避或有超限拒收记录。仅一票有效也计票，零票按基准送独立复核。" : "此批按开批规则须至少两张有效票。"}</p>
     ${form("tally", submit("封存并计算两种表决结果"))}`);
  }
  if (b.cancellation) sections += card("取消依据", `<p>${esc(b.cancellation.reason)} · ${esc(b.cancellation.actor)}</p>`);
  if (b.tallies) {
    const t = b.tallies;
    if (t.basis === "baseline") {
      sections += card("零张有效票 · 独立复核", "<p>按基准排序送审，" +
        (t.proposed ? "优先复核 " : "并列最高分需人工判断，候选为 ") + esc(b.baseline.join("、")) + "。</p>");
    }
    const reports = [["等权表决",t.equal], ["动态权重",t.adaptive]];
    sections += card("表决结果", table(["模式", "推荐", "票值"], reports.map(([label, row]) => [
      label, esc(row.candidate ?? (row.leaders.length ? "并列 " + row.leaders.join("、") : "无票")),
      Object.entries(row.scores).map(([id,value]) => esc(id) + " " + fraction(value)).join(" · ")
    ])) + (b.tallies.proposed && !b.baseline.includes(b.tallies.proposed) ?
      '<p class="notice">正式推荐偏离基准，需独立复核。</p>' : ""));
  }
  const ballots = Object.entries(b.votes_history).flatMap(([name, history]) =>
    history.map(v => [esc(name), esc(v.seq), esc(v.candidate ?? "回避"), esc(v.reason), esc(v.reference) + (v.file_sha256 ? "<small class=hash>" + esc(v.file_sha256) + "</small>" : ""), v.exception ? status("偏离", "warning") : ""]));
  if (ballots.length) sections += card("具名意见与修改记录", table(["委员", "序号", "申请", "理由", "证据编号", "提示"], ballots));
  if (b.challenge) sections += card("复核异议", `<p>${esc(b.challenge.reason)} · ${esc(b.challenge.reference)} · 原复核人 ${esc(b.challenge.previous.actor)}</p>`);
  if (auditor && b.phase === "review") sections += card("独立复核", form("authorise",
    `<div class="formgrid">${select("结论", "action", ACTION, b.tallies?.proposed ? "uphold" : "correct")}
    ${select("核准对象", "candidate", {"":"暂缓时留空",...choices}, b.tallies?.proposed || "")}</div>` +
    field("例外主题（自拟，选填）", "topic", 'maxlength="120"') + note("独立复核理由") + source("独立证据编号") + attachment() + submit("签发复核结论")));
  if (b.authorisation) {
    const a = b.authorisation;
    sections += card("复核结论", `<p><strong>${ACTION[a.action]} · ${esc(a.candidate ?? "未分配")}</strong></p>
      <p>${esc(a.reason)} · ${esc(a.reference)} · 复核人 ${esc(a.actor)} · 记录 ${a.seq}</p>`);
  }
  if (b.phase === "authorised") {
    if (analyst) sections += card("登记最终决定", b.migration_pending
      ? '<p class="notice" id="migrationReleaseNotice">本机构领域有旧诚信限制待归类。审计员完成双人确认后方可登记。</p>'
      : form("release", source("银行业务登记编号或演练编号") + submit("登记复核后的决定")));
    if (analyst || auditor) sections += card("对复核结论提出异议",
      `<details><summary>提交异议并交另一位审计员复核</summary>${form("challenge", note("异议理由") + source() + attachment() + submit("提交异议"))}</details>`);
  }
  if (b.release) {
    sections += card("首次决定登记", `<p>${esc(b.release.candidate ?? "未分配")} · ${esc(b.release.reference)} · ${esc(b.release.actor)}</p>`);
    if (b.effective.seq !== b.revision_head || b.effective.authorisation !== b.release.authorisation)
      sections += card("目前有效的决定", `<p>${esc(b.effective.candidate ?? "未分配")} · ${esc(b.effective.reference)} · #${b.effective.seq}</p>`);
    if (analyst || auditor) sections += assessmentView(b, auditor);
  }
  if (analyst && ["voting","review","authorised"].includes(b.phase)) {
    sections += card("取消未登记批次",
      `<details><summary>撤销此批次</summary>${form("cancel", note("取消原因") + submit("保留记录并取消"))}</details>`);
  }
  if (auditor && ["released", "cancelled"].includes(b.phase) && b.method === "slot-1-v2") {
    sections += card("单案审计导出",
      '<div class="actions"><button id="downloadCase">下载本案证据</button></div>' +
      '<small>其他批次只保留校验摘要。核验时请另行取得独立保管的检查点。</small>');
  }
  return top + sections;
}

function assessmentView(b, auditor) {
  const weightRows = Object.entries(b.weights).map(([name, w]) => [
    esc(name), esc(w.n), w.mean === null ? "待验证" : fraction(w.mean, 1),
    fraction(w.weight), fraction(w.effective), w.restricted ? "正式限制生效" : "正常"
  ]);
  const records = Object.entries(b.assessments).map(([name, record]) =>
    [esc(name), FINDING[record.finding], esc(record.actor), esc(record.reason), esc(record.reference)]);
  let result = card("开批时的权重快照", table(["委员", "已验证次数", "累计均分", "判断权重", "生效权重", "诚信状态"], weightRows));
  if (records.length) result += card("当前判断证据", table(["委员", "结论", "评价人", "理由", "证据编号"], records));
  if (!b.staffing.pair_required) {
    result += card("委员评价", "<p>本批无有效票，无需评价。被拒绝的提交和回避记录均不改变委员权重。</p>");
  } else if (auditor && b.staffing.assessors.includes(ui.user.name)) {
    const eligible = Object.fromEntries(Object.entries(b.votes).filter(([name,v]) =>
      v.candidate && !b.pending_assessments?.[name] && b.assessments[name]?.actor !== ui.user.name)
      .map(([name]) => [name,name]));
    const binding = b.effective.topic && b.effective.candidate && !b.baseline.includes(b.effective.candidate)
      ? '<label id="linkSupport" hidden><input type="checkbox" name="supports_decision" value="' + b.effective.seq +
        '">本次证据明确支持第 ' + b.effective.seq + ' 条登记的理由“' + esc(b.effective.topic) +
        '”，可用于跨批次规则复查</label>' : "";
    if (Object.keys(eligible).length) result += card("登记判断证据", form("assess", `<div class="formgrid">${select("审批委员", "reviewer", eligible)}
      ${select("评价结论", "finding", FINDING, "indeterminate")}</div>` +
      '<small>证据不足的结论仍会留痕。按现行规则，该结论暂不计入新批次的委员权重。</small>' +
      binding + note("先写明这次判断如何被验证") + source("独立证据编号。已有评价时，此操作提交待确认的修订") + submit("登记／提出修订")));
    else result += '<p class="notice">暂无可直接评价的委员。修订自己的评价须由其他评价人提出。</p>';
    const pending = Object.fromEntries(Object.entries(b.pending_assessments ?? {})
      .filter(([,record]) => record.actor !== ui.user.name).map(([name, record]) =>
      [name, `${name} · ${FINDING[record.finding]} · ${record.actor}` +
        (record.support_link ? " · 支持 #" + record.support_link.decision + " " + record.support_link.topic +
          (record.support_link.decision !== b.effective.seq ? "（决定已变更，请驳回重提）" : "") : "")]));
    if (Object.keys(pending).length) {
      result += card("审理待确认的评价修订", form("assessResolve",
        select("修订提案", "reviewer", pending) + select("处置", "action", {confirm:"确认修订",dismiss:"驳回修订"}) +
        note("独立确认或驳回理由") + source("独立证据编号") + submit("登记处置")));
    }
  }
  if (b.outcomes.length) result += card("后续履约观察", table(["日期","状态","依据","登记人"], b.outcomes.map(o =>
    [esc(o.observed_on) + " · " + esc(o.candidate),PAY[o.status],esc(o.reference),esc(o.actor)])));
  if (b.effective.candidate) result += card("追加履约观察 · " + esc(b.effective.candidate), form("outcome",
    `<div class="formgrid">${select("状态", "status", PAY)}${field("观察日期", "observed_on", 'type="date" required')}</div>` +
    source("贷后材料编号") + submit("追加观察")));
  return result;
}

function bindBatches() {
  root.querySelectorAll("[data-batch]").forEach(node => node.onclick = async () => {
    if (ui.selected === node.dataset.batch) return;
    ui.selected = node.dataset.batch;
    showMessage("");
    await safeRender();
  });
  if (named("newBatch")) named("newBatch").onclick = async () => { ui.selected = "new"; showMessage(""); await safeRender(); };
  if (named("candidateFile")) named("candidateFile").onchange = async event => {
    const file = event.target.files[0];
    if (!file) return;
    if (file.size > 150000) { showMessage("文件过大，请拆成可比批次。",true); return; }
    try { named("candidateText").value = await file.text(); }
    catch { showMessage("无法读取文件。", true); }
  };
  const creation = named("createBatch");
  if (creation) {
    const showMigration = () => {
      const waiting = Object.hasOwn(ui.migrationDomains, creation.elements.domain.value);
      named("migrationOpenNotice").hidden = !waiting;
      creation.querySelector('button[type="submit"]').disabled = waiting;
    };
    creation.elements.domain.oninput = showMigration;
    creation.elements.data_class.onchange = showMigration;
    showMigration();
  }
  register("createBatch", async (data, node) => {
    const result = await api("/batches", {
      id: data.id, title: data.title, domain: data.domain, policy: data.policy,
      budget_minor: minorUnits(data.budget), currency: data.currency, data_class: data.data_class, mode: data.mode,
      reviewers: new FormData(node).getAll("reviewer"), candidates: parseCsv(data.candidates),
    });
    ui.selected = result.batch;
    showMessage("批次已冻结，委员可分别登录提交意见。");
    await render();
  });
  if (!ui.batch) return;
  const b = ui.batch;
  const path = `/batches/${encodeURIComponent(b.id)}`;
  if (named("downloadCase")) named("downloadCase").onclick = () =>
    downloadAudit(`cases/${encodeURIComponent(b.id)}`, `credreview-case-${b.id}.json`);
  if (named("handoff")) named("handoff").onclick = () => named("logout").click();
  if (named("linkSupport")) {
    const form = named("assess"), box = form.elements.supports_decision;
    const updateLink = () => {
      const matching = form.elements.finding.value === "supported" &&
        b.votes[form.elements.reviewer.value]?.candidate === b.effective.candidate;
      box.checked = false;
      box.disabled = !matching;
      named("linkSupport").hidden = !matching;
    };
    form.elements.reviewer.onchange = form.elements.finding.onchange = updateLink;
    updateLink();
  }
  register("assessResolve", async data => {
    await api(`${path}/assess`, {...data, proposal: b.pending_assessments[data.reviewer].seq,
      supersedes: b.assessments[data.reviewer].seq});
    showMessage("评价修订处置已登记。");
    await render();
  });
  const ballot = named("ballot");
  if (ballot) {
    const previous = b.votes[ui.user.name];
    if (previous) {
      ballot.elements.reason.value = previous.reason;
      ballot.elements.reference.value = previous.reference;
    }
    const selectCandidate = ballot.elements.candidate;
    if (previous && previous.candidate === null) selectCandidate.value = "";
    const notice = named("exceptionNotice");
    const description = notice.textContent;
    const flag = () => {
      const selected = b.candidates.find(c => c.id === selectCandidate.value);
      const rejected = selected && (!selected.eligible || selected.amount_minor > b.budget_minor);
      const exception = Boolean(selected && !rejected && !b.baseline.includes(selected.id));
      notice.hidden = !exception && !rejected;
      notice.textContent = rejected ? "此项超预算或不符合资格。提交仅留痕，计为已回应，不会替换已接受的投票。封存前可改投。" : description;
      ballot.elements.reference.required = exception;
    };
    selectCandidate.onchange = flag;
    flag();
  }
  for (const [id, kind] of [["changeDecision","decision"],["changePolicy","policy"]]) {
    register(id, async data => {
      await api(path + "/propose-revision", {...data, kind, candidate:data.candidate || null, base:b.revision_head});
      showMessage("已提交独立复审，当前决定仍有效。");
      await render();
    });
  }
  const transform = {
    "withdraw-revision": data => ({...data, proposal:b.pending_revision.seq}),
    "review-revision": data => {
      if (!data.approve) throw Error("请选择独立复审结论。");
      return {...data, approve:data.approve==="true", proposal:b.pending_revision.seq};
    },
    "register-revision": data => ({...data,authorisation:b.pending_revision.approval.seq}),
    ballot: data => ({...data, candidate: data.candidate || null, supersedes: b.votes[ui.user.name]?.seq ?? null}),
    tally: () => ({}),
    authorise: data => ({...data, candidate: data.candidate || null}),
    release: data => ({...data, authorisation: b.authorisation.seq}),
    challenge: data => ({...data, authorisation: b.authorisation.seq}),
    assess: data => ({...data, ...(data.supports_decision ? {supports_decision:Number(data.supports_decision)} : {}),
      supersedes: b.assessments[data.reviewer]?.seq ?? null}),
    outcome: data => data,
    cancel: data => data,
  };
  for (const [action, prepare] of Object.entries(transform)) {
    register(action, async data => {
      await api(`${path}/${action}`, prepare(data));
      showMessage("已登记，原始历史保留。");
      await render();
    });
  }
}

async function auditPage() {
  const [events, reviewers, migration] = await Promise.all([
    api("/integrity"), api("/users"), api("/migration"),
  ]);
  const proposals = events.filter(e => e.type === "integrity_proposed");
  const users = Object.fromEntries(reviewers.map(person => [person.name, person.name]));
  const refs = Object.fromEntries(proposals.map(e => [String(e.seq), `${e.seq} · ${e.payload.reviewer}${e.payload.legacy_proposal ? " · 旧限制 #" + e.payload.legacy_proposal : ""}`]));
  const exports = '<div class="actions"><button id="downloadBundle" class="primary">导出完整审计数据</button><button id="downloadCheckpoint">导出摘要检查点</button></div><small>完整数据含批次、人员和理由，仅交授权核验方。存在正在独立投票的批次时，仍可导出摘要。</small>';
  let result = card("审计导出", exports) + card("提出程序诚信认定",
    form("integrityProposal", `<div class="formgrid">${select("委员", "reviewer", users)}
      ${field("领域", "domain", 'required value="working-capital"')}${select("数据环境", "data_class", DATA)}</div>` +
      note("正式调查认定理由") + source("正式案卷编号") + submit("提交第二人确认")));
  if (migration.restrictions.length) {
    const pending = Object.fromEntries(migration.restrictions.map(item =>
      [String(item.seq), `#${item.seq} · ${item.domain} · ${item.reviewer} · ${item.reference}`]));
    result += card("旧版诚信限制待归类",
      '<p class="notice">待归类期间，机构领域暂停开批及登记。请核对原始档案，提交归类并由另一名审计员确认。</p>' +
      form("migrationProposal", select("旧限制", "legacy_proposal", pending) +
        select("确认的数据环境", "data_class", {"":"请选择", ...DATA}) +
        note("档案确认依据") + source("迁移档案编号") + submit("提交归类提案")));
  }
  if (proposals.length) result += card("确认或恢复认定",
    form("integrityFollow", `<div class="formgrid">${select("原始认定", "proposal", refs)}
      ${select("操作", "action", {confirm:"第二人确认认定", propose_restore:"提出恢复", restore:"第二人确认恢复"})}</div>` +
      note("依据和理由") + source("正式案卷编号") + submit("登记")));
  if (events.length) result += card("程序诚信认定记录", table(["序号","操作","委员","领域","数据环境","审计员","案卷编号"],
    events.map(e => [esc(e.seq), INTEGRITY[e.type], esc(e.payload.reviewer), esc(e.payload.domain), esc(DATA[e.payload.data_class] ?? "旧版未分区"), esc(e.actor), esc(e.payload.reference)])));
  return result;
}

function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

async function downloadAudit(path, filename) {
  try {
    const response = await fetch(`/api/audit/${path}`, {headers:{Accept:"application/json"}});
    if (!response.ok) {
      const problem = await response.json();
      throw new Error(problem.error || "无法下载审计记录。");
    }
    download(await response.blob(), filename);
    showMessage("文件已生成。");
  } catch (error) { showMessage(error.message, true); }
}

function bindAudit() {
  for (const [id, kind] of [["downloadBundle", "bundle"], ["downloadCheckpoint", "checkpoint"]]) {
    named(id).onclick = () => downloadAudit(kind, `credreview-${kind}.json`);
  }
  for (const [id, prepare] of [
    ["integrityProposal", data => ({...data, action:"propose"})],
    ["integrityFollow", data => ({...data, proposal:Number(data.proposal)})],
    ["migrationProposal", data => ({...data, action:"reclassify", legacy_proposal:Number(data.legacy_proposal)})],
  ]) {
    register(id, async data => {
      await api("/integrity", prepare(data));
      showMessage("书面认定记录已登记。");
      await render();
    });
  }
}

async function bootstrap() {
  try {
    ui.user = await api("/me");
    ui.page = ui.user.role === "admin" ? "users" : "batches";
    await render();
  } catch (err) {
    if (ui.user) showMessage(err.message, true);
    else loginScreen();
  }
}
bootstrap();
