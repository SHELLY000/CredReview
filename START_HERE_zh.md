# CredReview 0.7.0 使用说明

先将项目完整解压。升级前备份已有数据库。旧工作台保留原有配置。三方签名须使用新建工作台。

## 区块链金融演示

1. 双击 `CredReview_Reviewer_Demo.html`，选择中文、区块链回放。查看授信从 LC-018 更正为 LC-012 的过程。两名监督员在业务系统审议规则，链上的三个地址负责提交、复核和确认摘要。
2. 打开 `reproduction/controls/report.html`，切换到中文，试着移除中间一条记录，再移除最后一条。观察留存日志末端摘要和逐项对账的作用。页面仅展示存档实验。
3. 在 Windows 上双击 `Run_Blockchain_Demo_Windows.cmd` 可重新部署本地合约。完整对照实验见 `docs/controls.md`。三个签名进程在同一主机上，均使用临时测试密钥。禁止输入真实客户资料或使用有真实资产的钱包。
4. 本地普通工作台仍可脱链使用。无需修改投票公式、历史账本和公开材料 S1。

## 沿用的政策与规则

新批次默认按北京时间（UTC+08:00）填写履约观察日期，已开立批次沿用原来的日历，协议 12 及更早批次沿用 UTC。表单显示本批次的时区和日期上限，跨日后请刷新页面。如需沿用 UTC，在启动软件前设置环境变量 `CREDREVIEW_OBSERVATION_ZONE=UTC`。批次开立后，改变环境变量不会改变该批次的日界。事件时间戳仍用 UTC。

第 14 版规则检查指令中是否出现词表内的第二个动作。即使中间加了副词，如 “File documents & immediately verify invoices.”，或出现从句，如 “File documents before you verify invoices.”，也要拆开复核。名词列表 “File documents, invoices.” 仍可使用。此项检查可能将兼作动词的名词送回复核。词表外的表达仍需人工判断。

升级前备份数据库并导出完整账本，运行 `credreview preflight FULL_EXPORT.json`。旧记录按原规则回放。若提示旧规则需要拆分，先按监督流程替换或退役，再开新批次。未登记的旧公告需重新发布并重新审批。示例 `credreview preflight reproduction/protocol13/U01.json` 会提示第 36 号条款需拆分，返回非零退出码符合预期。修订后可核对 `reproduction/protocol13/repaired.json`。

## 公开记录验证

双击打开 `reproduction/minutes/minutes.html`，可切换中英文、按机构筛选或导出当前列表。打开来源链接时才需要联网。先查看“无法复算”的 6 项，再查找 SD01 与 WI03，分辨“通过否决申请的动议”和“动议未获通过”。查找 AP089416XX 和 AP089472XX 可核实两组需要回看原文的记录。这是对 27 份会议材料的回顾性复核，未接入任何银行业务系统。

安装后在项目根目录运行以下三行，目录名须未使用。

```bash
credreview audit-minutes --out audit-output --fail-on-mismatch
python scripts/probe_minutes.py --out probe-output
python tests/check_minutes.py audit-output probe-output
```

需要检查自行整理的数据时，按 `docs/minutes.md` 复制两张空表的表头并填写。使用 `--input entry-a --compare entry-b` 比较两份按相同规则独立录入的材料。先核对来源，再解释差异。无差异不能排除两份材料存在相同错误。人工扰动实验与实际会议互相独立，原始编码不会被改动。

## 无需安装即可检查研究结果

1. 在浏览器打开 `reproduction/tie_study.html`。右上角可切换中文。选择复验组、能力变化后和全部等权未决案例，即可查看论文表 5 右下角的 255 个模拟案例。
2. 将“全部历史”与“最近 20 次”对照。前者正确 65、错误 186、未决 4，后者正确 184、错误 57、未决 14。切换到能力稳定场景，前者正确 321、后者正确 306。两种场景不能相加。
3. 拖动延后处理代价滑块，查看不同假设下的总损失。该参数由读者设定。点击导出按钮可保存当前表格，导出字段与英文研究说明一致。
4. 打开根目录的 `CredReview_Reviewer_Demo.html`，切换到中文，检查四个三比一案例。区块链页面使用 0.7.0 的本地 Ganache 记录，不会发起交易。

## 新增的延迟反馈实验

打开 `reproduction/delay/delay.html`，选择能力变化后或稳定场景，再切换 6 档反馈延迟和 12 组种子。每次比较使用同一批案例。延迟 180 轮时，变化后的评估尚来不及进入本次观察期。页面为合成数据研究工具。

装好软件后可在项目根目录试用以下命令，每次指定一个尚不存在的输出目录。

```text
credreview replay-panel src/credreview/examples/panel.csv --first-round 2 --out panel-output
```

查看 panel-output 中的 decisions.csv 和 summary.json。小样例有 6 条虚构记录，第 2 轮起有 4 条，3 条为未获独立裁决的平票，其中 2 条有可评分的参照答案。可按 docs/panel-replay.md 替换成合规去标识数据。每名评审固定一列，反馈时间是首次可用的轮次，参照答案只用于评分。不要上传客户原始信息。该命令不写入业务库。

## Windows 本地工作台

安装 Python 3.11 或更新版本。双击 `Start_Training_Windows.cmd`，首次安装依赖通常需要联网。启动后访问 http://127.0.0.1:8765 。训练账户见 `docs/user-manual.md`，请仅用于模拟数据。以经办人身份打开 TRAIN-001 或 TRAIN-002。若已有旧库，请先完整备份，避免直接复用旧版本的运行目录。新建训练库时须使用 `demo --seed`。

## 复核论文

- 图 5 使用 `reproduction/delay/delay_summary.csv`。逐案结果和 24 个可复用的合成面板在同一目录。
- 表 3 对应 `reproduction/experiment_3to1.json`，表 4 对应 `reproduction/summary.json` 中的主实验。
- 表 5 与图 4 使用 `reproduction/tie_summary.csv` 和 `reproduction/replication/tie_summary.csv`。两组分别使用种子 0–11 和 12–23。逐案数据为相应目录的 `tie_cases.csv`。
- `equal_unresolved` 覆盖全部等权未决案例。`full_resolved` 仅覆盖其中全历史方案可以裁决的案例。用不同分母会得到不同的随机对照结果。
- `docs/TESTING-v0.6.2.md` 提供复现命令。scikit-learn 只用于独立计票核对，图件脚本另需 Matplotlib。
- `reproduction/validation/` 保存测试结果。Windows 原生和完整浏览器流程仍待在相应环境复测。两套 12 种子结果都是模拟，不能直接推出真实银行客户效果。

## 升级政策

第 14 版沿用第 12 版的要求，系统会同时检查“保留”和“归档”的职责范围。当相反要求适用于相同对象时，系统暂停公示，等待澄清。既有历史记录仍按原协议回放。升级前对完整导出文件运行 `credreview preflight 文件名.json`，由业务人员处理待澄清条款并重新审批尚未登记的旧公示。正式的内部脱敏工作台继续使用等权建议，窗口和时间衰减仅用于研究对照。

如新政策刚生效、还没有开批就被预检拦下，请回到登记该政策的原批次，在“登记后纠错”中选择“修订需拆分的现行条款”。指定条款和新版本号，提出替代或废止申请。经独立复审、公示和两名监督员同意后登记，再导出复查。需要增加的其他动作须另行送审。

## 维护者发布检查

将解压后项目目录中的内容同步到仓库根目录，保留隐藏文件和 `.github/workflows/ci.yml`。安装时选择 0.7.0 的 wheel，旧版文件仅供回溯。上传前到项目根目录运行 `python scripts/verify_distribution.py`。本地检查只对应本次分发的原文件。如日后修改 README 或引用元数据，请同步更新校验清单。旧版 DOI 不可用作本版 DOI。
