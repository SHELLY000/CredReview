# CredReview 检查报告（第二轮）

- **检查日期**：2026-12-08
- **检查对象**：CredReview v0.1.2（`D:/Tencent/下载/我想迭代/CredReview`）
- **检查方式**：主代理调度 + 三席并行审查（正确性 / 安全 / 科研可信性）→ 按门禁分级修复 → 验证席独立复检
- **门禁规则**：先报后修；低/中风险报完即修；高风险逐条经用户确认

---

## 一、总体结论

第二轮复查以**回归排查**（第一轮 21 项修复 + 研究整改 8 项是否引入新缺陷）与**遗留项收口**为重点。共发现 **16 项**问题：**1 项高风险、7 项中、8 项低**。全部 16 项已完成修复并通过验证席独立复检（高风险 wheel 项经用户确认后于同日重建验证，见第二节）。

**测试基线**：32 → **45 项全绿**（新增 13 个回归测试，覆盖本轮全部修复点）。

**诚信红线抽查通过**：docs/research.md、summary.json、稿件三处数字交叉一致；「等权在已决案件正确率上领先」等不利结果如实披露，无淡化。

---

## 二、第二轮发现清单与处置状态

### 高风险（1 项，已修复）

| ID | 问题 | 位置 | 状态 |
|---|---|---|---|
| 漏-wheel | `dist/credreview_workbench-0.1.2-py3-none-any.whl` 为全部修复之前的构建产物，而 `Start_Training_Windows.cmd` 安装运行的正是该 wheel——经 Windows 启动器部署的软件不含任何修复 | dist/、Start_Training_Windows.cmd | ✅ **已修**（用户确认后重建 wheel：临时环境安装验证 6 项包内机制全在、serve/verify/replay/verify-case 修复参数齐全、旧包确认不含修复；旧包备份于 `dist/_backup_pre_fix/`） |

### 中风险（7 项，已修复并通过复检）

| ID | 问题 | 修法摘要 | 状态 |
|---|---|---|---|
| COR2-001 | replay 误杀 COR-003 之前的旧账本（旧语义 indeterminate 权重快照必然比对失败） | 权重公式版本化（`weight_formula` 字段）+ 旧语义兼容重算，新账本仍严格比对 | ✅ 已修 |
| COR2-002 | integrity 事件（batch=None）零校验，孤儿 `integrity_confirmed` 可过 verify，且业务路径抛 KeyError 裸 500 | 补 integrity 链引用存在性/双人制校验，缺引用改抛 RuleError | ✅ 已修 |
| COR2-003 | validate_transitions fail-open：改票回避链误过、assessed 直连误过、无提案 dismiss 误过、提案人自 confirm 无拦 | 校验器跟踪每人最新票与 pending 提案状态 | ✅ 已修 |
| COR2-004 | authorised 策略未校验：action=uphold 但 candidate≠proposed 的链 verify 通过 | 按写路径口径校验 tallied 与 authorised 一致性 | ✅ 已修 |
| SEC2-001 | `tests/check_windows.ps1` 未跟上 SEC-006 退出码语义，Windows CI 验收必挂 | verify 补 `--allow-prefix` | ✅ 已修 |
| TRS2-001 | 稿件「In every setting…left unresolved」为绝对化表述，与 independent_review_error 的 589 例已决分歧矛盾 | 稿件限定为「七个共模设定」并补非共模分歧句 | ✅ 已修 |
| TRS-010 | South German 派生过程未脚本化（遗留项升级处置） | 新增 `scripts/extract_south_german.py`，双 SHA-256 校验，实跑与 bundled CSV 字节一致 | ✅ 已修 |

### 低风险（8 项，已修复并通过复检）

| ID | 问题 | 状态 |
|---|---|---|
| SEC2-002 | Secure Cookie 按请求 Host 判定可被反代透传绕过 → 改部署级 `--cookie-secure=auto/always/never` | ✅ 已修 |
| COR2-005 | CSV 引号内换行致行号漂移、EOF 空白行语义不一致 | ✅ 已修 |
| COR2-006 | set_active 自改检查先于 role guard（400/403 错位） | ✅ 已修 |
| 漏-001 | reauthorise 后 challenge 投影残留，released 案件 UI 误显示「复核异议」 | ✅ 已修 |
| 漏网2 | replay/verify-case 无检查点仍 exit 0，与 verify 语义不一致 → 镜像守卫 | ✅ 已修 |
| SEC2-003 | 孤儿 integrity 事件 KeyError（与 COR2-002 同源，一并修复） | ✅ 已修 |
| TRS2-002 | 稿件摘要「among cases that both policies resolve」口径不准 → 改「decided-only accounting」 | ✅ 已修 |
| TRS2-003 | random_tie「accuracy between」仅对 right 成立 → 稿件按指标分述 | ✅ 已修 |

### 测试缺口（中低，已补）

- `tests/test_research.py` 新增 independent_review_error 独立性金标准（钉死 589 分歧转移表）→ ✅ 已补。

---

## 三、回归验证摘要（第一轮修复项均仍成立）

- COR-001~006、SEC-001~007 全部抽样复测**仍成立**；validate_transitions 未误杀合法链（browser-demo 含 challenge 分支的全链 verify/replay/verify-case 通过，与存量产物逐字段一致）。
- 研究整改产物与文档数字一致，旧场景零漂移保持（`reproduction/_backup_pre_noise/` 对照）。
- 稿件 v0.1.2 与代码/产物四方一致（indeterminate 口径、八场景、1,759 事件、验证口径）。

## 四、遗留项台账

| 事项 | 风险 | 状态与建议 |
|---|---|---|
| dist wheel 旧包 | **高** | ✅ 已重建并验证（旧包备份 dist/_backup_pre_fix/） |
| TRS-004 首评单人制（双人制属产品工作流变更） | 中低 | 维持如实披露（operations.md 已明示），待用户拍板 |
| 浏览器验收（Playwright/Chromium）与 Windows 装机全流程 | — | 本机无 Chromium，未实跑；verify 修复点经 CLI 冒烟证实 |
| parseCsv 无 JS 自动化测试 | 低 | node 手测通过；如需可建 JS 测试通道 |
| 反代后 per-IP 限速塌缩为单桶 | 低 | 已知设计限制（operations.md 有记载） |
| 研究模拟种子公开可预测 | 信息 | 设计如此（可复现性优先），产品凭据均用 `secrets` |
| 稿件竞争利益/基金声明占位符 | — | 待作者确认 |
| GitHub 仓库未推代码、无 DOI | — | 用户已决定暂不推送；投稿前需推代码 + Zenodo DOI |

## 五、验证席复检结论

**有条件通过**：45 项测试全绿；8 项抽样（旧账本 replay、孤儿事件、对抗链、Host 伪造、退出码、派生脚本哈希、稿件一致性）全部实测通过。附带说明：修复席「测试零改动/reproduction 未触碰」表述不精确——旧断言的 2 处改动属第一轮行为修正（均有注释），reproduction 扩展属研究整改批次，均非本批引入。

---

*报告生成：2026-12-08 · 主代理汇总 · 本报告仅描述检查与修复状态，不构成对软件在生产环境适用性的担保。*

---

## 附：第三轮投稿前终检（2026-12-08 下午）

以 SoftwareX 审稿人视角验收（安装运行 / 文档元数据一致性 / OSP 合规与复现）：

- **安装运行**：干净 venv 装 wheel → 演示 → 登录 → 投票约 5 分钟可通；evaluate 24.8s 复现一致；45 测试全绿。（低卡点：README_ZH 缺 evaluate/测试命令→已补）
- **软件侧中/低 8 项已修**：README/Release_Notes 仓库信息与 CITATION.cff 矛盾、test_results.txt 旧基线（17→45）、replayed-batch.json 漂移（已按新语义重导）、sign --prior 文档、API 角色标注、pyproject authors/urls、DATA_LICENSE 措辞、README_ZH 命令补齐。
- **稿件侧**：两张插图在另存时丢失——**已从 v0.1.1 恢复**；Data availability 的 scripts 表述已改。**待拍板**：①摘要 113 词/7 句不合 SoftwareX 150–250 词四句式；②缺 Software metadata 第二张元数据表且表号需重排。**待作者提供**：COI/基金/CRediT 声明；Zenodo DOI（投稿前）。
- **判定**：易拒五类风险均不命中；修完上述稿件项即可达可投稿状态。
