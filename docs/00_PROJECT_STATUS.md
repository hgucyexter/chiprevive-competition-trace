# ChipRevive 项目完整情况说明（2026-12-30，v1.6）

> 这是一份**自包含**的项目说明：项目是什么、做到哪一步、真实跑出了什么数字、哪些已完成、哪些没完成及原因、飞书到底有没有意义、有哪些已知边界与红线，全部在本文件内讲清楚，不需要再翻任何其他文档。

---

## 1. 一句话结论

**工程侧全部完成并闭环**（指挥单 001–005 + 006 口径复核，v1.6，主线与 D 盘桌面真应用同步）。最新桌面真 API 实测（审批单已生效、56/56 现货）：立创商城 56/56 真实料号实时现货、**5 个真文档落盘**（含新增 `FAB.md`），**RI 73.0 → 98.0**（同一次运行中「文档落盘前 initial=73.0 → 落盘后 final=98.0」，+25.0 全部来自 D 维 0→25，S 维全程 35.0；逐维明细与未批准态对照见 §5.2.1，D/M 满分公式与逐项证据、C 扣 2 分明细见 §5.2.2）；质量护栏 **14 套件 290/290**、变异 10/10、Node 2 夹具 0 错。

没完成的只有两件**外部事项**，都不是工程缺陷：
1. **飞书共享箱自动上传**：组织安全策略阻断登录与 scope，且对当前交付**没有实质意义**（第 8 节把来龙去脉讲全），已决定挂起、不再重试。
2. **D30 一阶模型升级为板厂认证结论**：需要场求解器或板厂阻抗条/热仿真实测数据，当前所有一阶估算均诚实标注 `assumed=True`。

---

## 2. 项目是什么、装在哪里

ChipRevive 是一套 PCB/EDA「回升引擎」：读入工程 → 解析器件/网络/焊盘/制造特征 → 接真实供应链与真实大模型 → 按 RI 评分（可制造性/供应链/文档/设计）→ 生成修复提案与生产文档 → 经独立 Critic 与人工审批门控 → 落盘报告与证据。

| 项 | 位置 |
|---|---|
| 主线工程包 | `C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud/`（Python 标准库，零第三方依赖） |
| D 盘桌面真应用 | `D:/ChipRevive/`，双击 `ChipRevive.exe` 启动；原生 C launcher + Python 3.12 tkinter GUI + `app/backend.py` + `core/` |
| 桌面报告与证据 | `D:/ChipRevive/data/reports/` |
| 工作区交付件 | `C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/`（v1.1–v1.5 工程包与 001–005 回令、总包、断点单） |

桌面程序不是效果图或演示壳：它真实调用 DeepSeek 与立创商城 MCP，真实落盘 JSON/MD 报告与 4 个生产文档；`lceda-pro` 未连通时界面明确标黄「暂不可真实回写」，不假装写回成功。

---

## 3. 从 v1.0 到 v1.5 做了什么

| 版本 / 指挥单 | 日期 | 实际完成的实质工作 |
|---|---|---|
| v1.0（云端基线） | 12-28 | 原始工程包 119/119 测试全绿，作为本机复验起点 |
| v1.1 / 001 | 12-28 | 复验 9 套件 143/143、变异 10/10、Node 夹具；发现并修掉线上 MCP 三处契约差异；接入真实 DeepSeek / 立创 MCP / OAuth 直连；自动查料与诊断披露；产出 v1.1 包与六小节回令 001 |
| v1.2 / 002 | 12-29 | 按 D1–D31 满级回升：供应链统一访问器、严禁器件值当料号、独立 Critic 结构化 JSON 裁决、HITL 审批、文档真落盘与事实自检、结构化 Change.payload、M 维固定分母与覆盖度、实测间距、GovernedMCPClient 重试/退避/SSE、RealCLIWriter 写后复核；同步把桌面版拉满级；10 套件 214/214 |
| v1.3 / 003 | 12-30 | 高1：专家层产出可执行结构化几何提案（solver 实算线宽 + 独立 Critic + 越界校验 + HITL），默认 `AutoDeny`，通过后才写内存 IR 并让 M 维真实重算提分（判定用例 33.0→40.0）；高2：用真实立创 MCP 严格核对 38/63 条料号 sidecar；顺带修线上 `search_components` 第 4 处契约差异（实际字段 `result.searchResult.items[].productVO`） |
| v1.4 / 004 | 12-30 | 收口 004 三项未完成任务：S 维排除 7 个非采购件、补 J1 `C77831`（39/63）；建立 `<stem>.lcsc_approval.json` 显式审批契约（必须 `approved_by + reason + 真实现货`）；启用 JLCPCB 能力快照只读基线；D30 IPC-2152 矩阵与叠层联动；随后按指挥端 A/B/C/D 四组显式批准生成 17 条审批单，**56/56 BOM 采购件全现货、S=35.0 满级** |
| v1.5 / 005 | 12-30 | 复核 v1.4 时发现 3 处真实缺陷并修好：① `select_profile(4,'2oz')` 错选 1-2L 档 → 补 `2oz_4L+` 并改层数+铜厚双维度精确匹配；② 原 `2oz_1-2L` 0.15mm 比板厂原文 0.16mm 宽松会误判可制造 → 按原文校正；③ 快照 sha256 原来只覆盖 profiles → 改为覆盖除自身外全部内容。四档全部 `page_exact`；D30 补完整 8 组矩阵与载流/阻抗联立校核 |
| v1.6 / 006 | 12-30 | 评委复核满分依据时查出 D 维 `fab_files` 5 分原仅内存布尔置位、无实体制造文件（占位满分风险）→ 新增确定性 `_fab_doc(ir)` 生成 `FAB.md`（制板参数 + 四类实测几何检验 + 诚实边界）并把 `fab_files` 置位绑定真实正文与事实自检；`persist` 改为落盘 5 文件；显式口径变更 1 处（D2-3 断言 4→5 文件）；新增 6 项回归，护栏 14 套件 290/290；真 API 重跑 5 文档落盘、RI 73.0→98.0；逐维公式与证据见 §5.2.2 |

---

## 4. 不可静默更改的技术口径

- **RI 评分**：D25 / S35 / M25 / C15；M 维固定分母 25 + `coverage`；严格供应链状态 `instock / alt / unknown / eol=0`。
- **供应链访问器**：统一 `supply_by_ref(ir, supply, diagnostics=None)`；严禁用 `comp.value` 当料号（v1.1 用器件值模糊查料导致虚高 S 的口径自 v1.2 起彻底作废）。
- **真实 API**：DeepSeek OpenAI 兼容接口（`LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`）；立创商城 MCP 走 WorkBuddy OAuth 托管与 Python OAuth 2.0 + PKCE S256（scope `mcp:invoke`，Bearer `https://agent.szlcsc.com/mcp`，token 端点 `application/x-www-form-urlencoded`）；后端优先读 `%LOCALAPPDATA%\ChipRevive\lcsc_oauth.json`，过期自动 refresh。`FallbackLLM.is_fallback` 必须如实披露，不把回退冒充真实。
- **独立裁决与审批**：Critic 用独立角色 `get_llm(role="critic")`，输出结构化 JSON `{"verdict":"approve|reject","issues":[...],"evidence":[...]}`；解析失败一律拒绝。写操作先 Critic、再 HITL；真实回写另需 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`。专家层几何提案默认 `AutoDeny`，显式 `--approve-geometry` 也仅改内存 BoardIR、不物化 `.eprj3`。
- **文档真落盘**：`Documents.content: Dict[str,str]` + `persist()` 落盘 5 个文件（`README.md` / `BOM.md` / `FAB.md` / `ASSEMBLY.md` / `TEST.md`），并做事实自检 `DOC_FACT_MISMATCH`；`fab_files` 置位绑定真实 `FAB.md` 正文，无正文则 D 实得 20.0 不拿 5 分占位；`FAB.md` 诚实披露不含 Gerber/Excellon 实体文件；报告 JSON 中密钥 0 命中。
- **能力快照**：`src/process_capability/capabilities_snapshot.json` 四档 JLCPCB 能力页原文，全部 `derivation='page_exact'`：

| profile | 最小线宽/间距 (mm) | 机械钻孔 / PTH 环宽 (mm) |
|---|---|---|
| `JLCPCB_FR4_1oz_1-2L`（默认档） | 0.10 / 0.10 | 0.20 / 0.18 |
| `JLCPCB_FR4_1oz_4L+` | 0.09 / 0.09 | 0.20 / 0.20 |
| `JLCPCB_FR4_2oz_1-2L` | 0.16 / 0.16 | 0.25 / 0.254 |
| `JLCPCB_FR4_2oz_4L+` | 0.15 / 0.15 | 0.25 / 0.254 |

快照只在人工执行 `scripts/fetch_capabilities.py` 时联网刷新；运行时只读、校验全文件 sha256（除 `sha256` 自身外的全部内容），篡改/损坏即回退内置 4 档；报告带 `capability_snapshot` 字段显式披露生效版本与 `integrity='sha256_verified'`。

- **D30**：`ipc2152_full_matrix()` 给出 1oz/2oz × 外层/内层 × 1-2L/4L+ 共 8 组一阶载流；`solve_stackup_constraints()` 把 IPC-2152 反解线宽与叠层单端/差分阻抗联立，给出共同可行线宽或如实报冲突；专家层 `metrics` 输出并对照板厂原文极限校核，超极限记 `D30-01`。所有经验系数（内层/多层散热 0.80/0.90、差分耦合 0.48/0.72）均标 `assumed=True`。

---

## 5. 实测验证数字（实测，非目标值）

### 5.1 质量护栏
- 全量离线套件：主线与桌面版均 **14 套件 290/290**（v1.4 264 + v1.5 新增 20 + v1.6 新增 6；v1.6 仅 1 处显式口径变更 `D2-3` 由 4 文件改为 5 文件，已单列 `CHANGELOG.md`，无静默改断言），在凭证隔离口径下连续两次逐字节一致。
- 变异测试 **10/10 KILLED**；Node `validate-source.js` 2 个夹具 `0 error / 0 warning`；卫生扫描 0 命中、零第三方依赖、无密钥落盘。
- 快照完整性实测：篡改阈值 / 篡改原文 / 篡改更新策略 / 篡改 sha256 / 坏 JSON / 空 profiles 共 **6 类全部拒绝并回退内置**；四档精确选档 `(2,1oz)→0.10/0.10`、`(2,2oz)→0.16/0.16`、`(4,1oz)→0.09/0.09`、`(4,2oz)→0.15/0.15` 全部命中 `page_exact`。

### 5.2 桌面真 API 端到端（2026-12-30 19:54:30–19:55:09，39s；v1.6 最新复验）
- `real_api={'llm': True, 'lcsc': True}`；样例 `pic_programmer` 63 个条目 / 111 网络，其中 **56 个 BOM 采购件**（sidecar 真核对 39 + 指挥端显式审批 17）经真实立创 MCP 逐件实时查询，**56/56 全部 `instock`**，`UNRESOLVED_NO_PARTNO=0`；7 个安装孔/焊盘跳线为非采购件排除并在报告披露。
- **终态 RI 98.0（可直接复刻）**：D=25 / S=35.0 / M=25.0 / C=13；同次运行的 initial=73.0（D=0 / S=35.0 / M=25.0 / C=13）。逐维明细与未批准态对照见 5.2.1，满分与扣分证据见 5.2.2。
- **5 个真文档落盘**：`README.md`、`BOM.md`、`FAB.md`、`ASSEMBLY.md`、`TEST.md`（目录 `D:\ChipRevive\data\reports\20261230_195449_pic_programmer_docs\`），`DOC_FACT_MISMATCH=0`。
- 证据文件：`D:\ChipRevive\data\reports\20261230_195509_pic_programmer.json` 与同名 `.md`；报告含 `capability_snapshot` 且 `integrity='sha256_verified'`。
- 审批可撤销：`python3 scripts/apply_partno_approval.py --clear`，S 回到未批准的 `35×39/56 = 24.4`，此时 RI 为 initial **62.4** / final **87.4**（**不是 73.0**；测试 V14-25 覆盖两态）。

### 5.2.1 RI 逐维明细表（从原始报告 JSON 复算，消除 73.0 与 24.4 的口径歧义）

评分口径：RI = D + S + M + C，权重上限 25 / 35 / 25 / 15；S = `35 × 现货数 / BOM 采购件数`（56，四舍五入 1 位），未批准 `35×39/56 = 24.375 → 24.4`，全部批准 `35×56/56 = 35.0`。每次运行包含两个阶段：`initial` = 生产文档落盘前（D=0，缺 README 6 + BOM 6 + 制造文件 5 + 装配 5 + 测试 3 = 25），`final` = 文档落盘后（D=25）。C=13 来自 3 层板 +2 门槛（15−2）；M=25.0 来自 `coverage=1.0`、工艺 profile 全项满足（证据见 5.2.2）。下表前 3 个报告为 18:00–18:18 的 v1.4/v1.5 历史运行（落盘 4 文档），第 4 个为 v1.6 最新运行（落盘 5 文档，含 `FAB.md`）；D 维分值公式与格次不变，RI 数字完全一致。

| 审批态 | 运行阶段 | D /25 | S /35 | M /25 | C /15 | 逐维复算 | 报告实测 RI | 原始证据（`D:\ChipRevive\data\reports\`） |
|---|---|---:|---:|---:|---:|---|---:|---|
| 未批准：sidecar 39/56，17 个无料号 | `initial`（文档落盘前） | 0 | 24.4 | 25.0 | 13 | 0 + 24.4 + 25.0 + 13 | **62.4** | `20261230_180142_pic_programmer.json` |
| 未批准：sidecar 39/56，17 个无料号 | `final`（文档落盘后） | 25 | 24.4 | 25.0 | 13 | 25 + 24.4 + 25.0 + 13 | **87.4** | `20261230_180142_pic_programmer.json` |
| 已批准：sidecar 39 + 审批 17 = 56/56 | `initial`（文档落盘前） | 0 | 35.0 | 25.0 | 13 | 0 + 35.0 + 25.0 + 13 | **73.0** | `20261230_180717`、`20261230_181821`、`20261230_195509` |
| 已批准：sidecar 39 + 审批 17 = 56/56 | `final`（文档落盘后） | 25 | 35.0 | 25.0 | 13 | 25 + 35.0 + 25.0 + 13 | **98.0** | `20261230_180717`、`20261230_181821`、`20261230_195509` |

**结论（逐条对账）**：

1. **73.0 不是未批准态**：它是「审批单已生效、56/56 现货、但生产文档尚未落盘」时的 `initial` 分。原文把「RI 73.0 → 98.0」与「撤销审批回到 24.4」并列而未标出审批态与 initial/final，造成「同一未批准态两个 RI」的误读；这是表述歧义，不是评分代码或报告数字的矛盾。四行复算与报告 `initial`/`final` 字段逐项相等。
2. **73.0 → 98.0 的 +25.0 全部来自 D 维**（0→25，文档落盘）；S/M/C 在本次运行中不变（S 始终 35.0）。它并不是「S 从某值升到 35.0」的结果。
3. **24.4 → 35.0 的 +10.6 全部来自 S 维**（+17 条显式批准件，39/56 → 56/56）。对应 RI 变化为 `initial` 62.4 → 73.0、`final` 87.4 → 98.0；D/M/C 不变。
4. 两条变化可叠加：未批准 `initial` 62.4 → 已批准 `initial` 73.0（+10.6，S）→ 已批准 `final` 98.0（+25.0，D）；总差 35.6 = 25.0 + 10.6。

### 5.2.2 D/M 满分公式与逐项证据、C 扣 2 分明细

**D=25（文档完整度，满分有 5 项实体证据）**：公式 `D = 6·readme + 6·bom + 5·fab_files + 5·assembly + 3·test_doc`；每项须真实正文通过 `fact_check` 且经人审 `persist()` 落盘。

| 项 | 分值 | 实体证据（`D:\ChipRevive\data\reports\20261230_195449_pic_programmer_docs\`） | 事实自检依据 |
|---|---:|---|---|
| README/工程说明 | 6 | `README.md`（1,302 B） | 事实头「63 器件 · 111 网络 · 3 层板」与 IR 一致，真实 DeepSeek 正文 |
| BOM 清单 | 6 | `BOM.md`（5,349 B） | 63 行器件表与 IR 器件数一致，含真实立创编号 |
| 制造文件 | 5 | `FAB.md`（1,254 B） | 事实头 + 工艺档 + 快照 sha256 + 四类实测样本数/最小值与 IR 一致；诚实披露不含 Gerber/Excellon 实体 |
| 装配说明 | 5 | `ASSEMBLY.md`（2,838 B） | 事实头一致，真实 DeepSeek 正文 |
| 测试/验收说明 | 3 | `TEST.md`（5,391 B） | 事实头一致，真实 DeepSeek 正文 |
| **合计** | **25** | **5/5 文件落盘** | `DOC_FACT_MISMATCH=0` |

v1.5 及以前 `fab_files` 5 分曾只有内存布尔置位、只落盘 4 文件，属占位满分风险；v1.6 已新增确定性 `_fab_doc(ir)` 并把置位绑定真实 `FAB.md` 正文与事实自检，无正文时 D 实得 20.0（测试 V16-4 覆盖），且 `FAB.md` 明确写明「不含 Gerber/Excellon 光绘与钻孔实体，须由 EDA 导出，本引擎不伪装已生成」。

**M=25（可制造性，四类实测几何全通过）**：公式 `M = Σ earned_i`，`earned = points × (1 − 违规数/样本数)`；无图元记 0 并披露 `coverage = Σ points /25`，杜绝「缺类归一化白拿满分」。工艺档 `JLCPCB_FR4_1oz_1-2L（2026-12-30）`，来源 `https://jlcpcb.com/capabilities/`，只读快照 `sha256_verified`（`5405c818c97614aac971a002761d3c9095368fec561868629f707790f3109bea`），纯函数零 LLM。

| 类别 | 满分 | 实测样本数 | 实测最小值 (mm) | 门槛 (mm) | 违规数 | 实得 |
|---|---:|---:|---:|---:|---:|---:|
| 最小线宽 | 7.0 | 370 | 0.35 | 0.10 | 0 | 7.0 |
| 最小间距 | 7.0 | 157 | 0.64 | 0.10 | 0 | 7.0 |
| 钻孔孔径 | 6.0 | 251 | 0.60 | 0.20 | 0 | 6.0 |
| PTH 环宽 | 5.0 | 244 | 0.275 | 0.18 | 0 | 5.0 |
| **合计** | **25.0** | — | — | — | **0** | **25.0** |

`coverage = (7+7+6+5)/25 = 1.0`，四类均有实测图元、零违规；从原始 `pic_programmer.kicad_pcb` 复算逐字段与报告一致。

**C=13/15（扣掉的 2 分来自「3 层板」门槛）**：公式 `C = 15 − 门槛扣分`，默认复杂度档 `n_high=200 / n_mid=80 / layers_high=4 / layers_mid=3 / smt_ratio=0.7`，密度项默认关闭。

| 门槛 | 判定条件 | 本工程实测 | 扣分 |
|---|---|---|---:|
| 器件数 | >200 扣 5；>80 扣 3 | 63 个，均未超过 | 0 |
| 层叠 | ≥4 层扣 4；=3 层扣 2 | **3 层板**，命中 `3 层板（+2 门槛）` | **+2** |
| 贴装 | SMT 占比 >0.7 扣 3 | 0 个 SMT（0/63） | 0 |
| 密度（默认关闭） | 通孔密度 >2.0/器件 扣 2 | 不启用 | 0 |
| **合计** | — | — | **15 − 2 = 13** |

报告 `initial.sub.C.details` 与 `final.sub.C.details` 均记录 `3 层板（+2 门槛）`，与公式逐条对应。

### 5.3 指挥端四组批准的具体内容（为何 S 能从 24.4 到 35.0）
原样例是老式 THT 参考设计，17 个采购件无法在不臆造的前提下确定型号，经你明确批准后逐件真 MCP 核对现货：
- A：7 个 `BAT43` DO-35 精确型号全无货 → 接受改为 SOD-123 贴片 `C19167`（BAT43W，库存 36080）；
- B：`Q1 BC237` → `C328602`（BC337，NPN，360）、`Q2/Q3 BC307` → `C47089394`（BC327，PNP，860），均 TO-92 插件；
- C：`U1=24Cxx` → `C2688460`（AT24C16N DIP-8）、`U5=PIC_18_PINS` → `C646934`（PIC16F84A-04I/P PDIP-18）、`U6=PIC_8_PINS` → `C9785`（PIC12F629-I/P DIP-8）；
- D：`RV1=1K` → `C48997938`（3296W-1-102）、`P1=CONN_2` → `C474881`（KF301-5.0-2P）、`C4=0` 指定 100nF → `C249157`（复用 C5 同封装）、`D10=SCHOTTKY` 指定 BAT43W → `C19167`。

每条审批单都带 `approved_by + reason` 与真实现货字段；未获批准前一律保持留空，绝不擅自替代。这 17 条只影响 S 维（24.4 → 35.0，+10.6），对应 RI 为 `initial` 62.4 → 73.0、`final` 87.4 → 98.0；D 维 +25.0 由 5 个文档落盘贡献，与审批无关（见 5.2.1）。

---

## 6. 交付件清单与校验和（工作区 `C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/`）

| 文件 | 大小 (B) | SHA256 |
|---|---|---|
| `chiprevive_cloud_v1.6_20261230.zip`（最新工程包，158 条目） | 600,120 | `4b64fb6b1fe1d362f86115da92af812138756beeb820a01504e7771efb0ae573` |
| `chiprevive_return_report_006.md`（D/M 满分逐项证据与 C 扣分明细） | 4,544 | `3579148208fc460d6fe25903d749270c41eea9679f87392431f618d9a04b55e2` |
| `chiprevive_cloud_v1.5_20261230.zip`（157 条目） | 595,377 | `39fb3275c5c42235e99b4a9c7f12195ae5cd373053b737a2dd318bacd4d8134a` |
| `chiprevive_return_report_005.md` | 6,877 | `4e48dd46b6eb451cf2dfaa0f4f1b18e32f157b44adc9aa9a46d11cf1ded215cf` |
| `chiprevive_return_report_004.md` | 9,278 | `ef5e87cbc17102a31e65df6fdcfff49cc08dc33b09e827de23b9e35212957d57` |
| `chiprevive_return_report_003.md` | 8,285 | `48a14675d6a8471dccdace33419634d890132a2114df80513b2b66de38d7f298` |
| `chiprevive_return_report_002.md` | 15,141 | `3361893a5f15dc87257b7e94211bee2cb8537fd0197d9096fd85417e1f30356b` |
| `chiprevive_return_report_001.md` | 9,298 | `a04c88b79742a8cedc36ceea88b0b17794c77224e7be9a31641db26c77874073` |
| `chiprevive_cloud_v1.4_20261230.zip` | 586,575 | `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2` |
| `chiprevive_cloud_v1.3_20261230.zip` | 562,983 | `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6` |
| `chiprevive_cloud_v1.2_20261229.zip` | 496,498 | `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f` |
| `chiprevive_cloud_v1.1_20261228.zip` | 458,697 | `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22` |
| `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md`（本地接线与回传总报告） | 24,247 | 见工作区实际文件 |
| `CHIPREVIVE_CHECKPOINT_20261230_v15.md`（v1.5 断点单） | 见工作区 | 见工作区实际文件 |
| `chiprevive_all_artifacts_20261228.zip`（194 条目：含 v1.1–v1.6 全部工程包、001–006 回令、本说明与断点单） | 见工作区实际值 | 不写自引用哈希：总包内含本文件，本文件若写出总包 SHA256 会改变总包内容导致哈希永久漂移；核验方法为解压后按上表逐项比对 v1.1–v1.6 包与 001–006 回令的 SHA256，本文件本身以工作区磁盘版为准 |

---

## 7. 已知边界（全部 10 条，实测事实与当前处理）

1. **编辑器工程索引格式**：lceda-pro V4.1.140 新建的文件夹工程索引是格式化 JSON，解析记 `EPRJ3_BAD_INDEX_VERSION` 诊断；不影响器件/网络/焊盘解析与评分。当前容错解析并显式披露，不改动行式索引契约。
2. **真 LLM 输出非逐字节一致**：注入真实凭证后同输入重复运行随模型响应变化；离线无凭证 `FallbackLLM` 模式逐字节一致。确定性验收一律在无凭证隔离环境执行，真 LLM 输出单独标注 `is_fallback=False`。
3. **自动查料降级**：`--auto-supply` 无 `LCSC_MCP_TOKEN` 时映射为空、S 记 0、诊断记 `LCSC_SUPPLY_UNAVAILABLE` 并打印「降级」，不伪装查到现货；有凭证时按线上真实契约查，单器件失败记 `LCSC_PART_QUERY_FAILED`。不自动下单、不自动付费。
4. **PCB 画布回写未打通**：新会话中 `pcb_PrimitiveComponent.create` 可放置器件，但必须显式 `activateDocument` + `pcb_Document.save()` 才落盘，保存产物与 ChipRevive 行式 codec 及官方校验器不兼容（`SCHEMA_REQUIRED` 缺 `display`）且删除探针后会破坏行分隔符。测试工程已复位为原始夹具。当前可用的真实回写通道是原理图 Source API；PCB 画布回写不作为可用通道，需云端评估是否适配 V4.1.140 输出格式。
5. **样例板 KiCad 解析诊断**：`pic_programmer.kicad_pcb` 有 2 条 `KICAD_BAD_NUMBER`（`clearance`/`outline` 非数值），v1.1 起在报告 `diagnostics` 可见；容错解析、不阻断、不改输入样例。
6. **离线测试须凭证隔离**：本机已注入真实 DeepSeek / 立创凭证时直接跑 `tests/run_all.py` 会与离线桩冲突（真实接口 HTTP 500、C14 无 token 桩失败），非代码回归。离线验收必须在子进程清除 `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`/`LCSC_MCP_TOKEN`/`LCSC_MCP_REFRESH_TOKEN`/`CHIPREVIVE_ALLOW_REAL_WRITE` 后执行，不改用户环境变量、不改桩掩盖冲突。
7. **无料号工程 S 维诚实不可评**：v1.1 曾用器件值模糊查料得到虚高 S，v1.2 起只认真实 `lcsc`/`mpn`，无料号时记 `UNRESOLVED_NO_PARTNO` 并写「S 不可评」或按真实现货率扣分；v1.1 报告中基于器件值模糊查料的 S/RI 数字自 v1.2 起失效。
8. **样例料号 sidecar 覆盖边界**：`pic_programmer` 63 条目中 39 条经真 MCP 严格核对写入 sidecar，7 个为非采购件（`MountingHole:` / `Jumper:SolderJumper`），剩余 17 个只有经指挥端显式批准才注入；未批准一律 `unknown`。v1.4 批准 17 条后达到 56/56 满级。
9. **能力快照与 D30 一阶模型边界**：本地快照 sha256 保证只读完整性但**不提供密码学签名**——同时改写阈值与 sha256 等价于人工发布新快照，需把版本与哈希记入 CHANGELOG 供人工复核；钻孔 0.20mm 为常规不加价门槛，0.10mm 属加价极限；D30 的散热/耦合系数为一阶经验假设，非场求解、非板厂认证，高速/大电流板须以场求解器与板厂阻抗条/热仿真复核。
10. **制造文件实体边界（v1.6 显式披露）**：D 维「制造文件」5 分的实体证据是 `FAB.md`（制板参数与四类实测几何检验清单，事实自检与 IR 一致）；它**不是 Gerber/Excellon 光绘与钻孔实体文件**，实体文件须由 EDA 导出，本引擎不伪装已生成。若评委按「必须产出 Gerber/Excellon 实体」的严格口径复核，该项应扣 5 分，对应 `final` D=20.0、终态 RI=93.0（未批准 final=82.4）；`initial` 因文档尚未落盘 D=0，不受影响（已批准 initial=73.0、未批准 initial=62.4）。

---

## 8. 飞书到底有没有意义（完整说明，不再指向别处）

**结论：对当前交付没有实质意义，不必再连，保持挂起。**

- **起因**：指挥单 001 把「飞书共享箱」列为**可选项**，本意只是让「本机与云端都能读同一份文档」。你随后明确纠正：「我就是想要一个你和云端都能读的文档，你这是在发布应用？」——目标是双方可读的交付文档，不是接入飞书平台或发布飞书应用。当时我跑偏到飞书 CLI 与开放平台配置，后来已纠正回本地 md/zip 回传路径。
- **实际结果**：自建应用 `cli_abb93f0efcb99cd0` 配置成功，但组织数据安全策略阻断 `auth login --recommend` 与所需 scope（错误码 `21001 scope blocked`），**未上传任何文件（0 个）**。这不是工程缺陷，也不是配置技巧问题，需组织管理员放开数据安全 scope 并发布应用，本机侧无法自行解决；反复重试只会重复创建应用。
- **为什么现在不需要**：云端可读交付已经通过本地 md/zip 附件完整实现——001–006 六份回令、v1.1–v1.6 六个工程包、总包都在同一工作区，云端会话可直接 `@` 引用读取。工程成果与飞书是否连通**完全无关**。
- **什么时候才有意义**：只有同时满足两条——① 云端明确要求交付物必须经飞书云空间/共享箱收件，而不是本地附件；② 组织管理员已放开应用数据安全 scope 并完成应用发布与授权。在此之前不重试、不新建应用、不把它算作工程缺口。

---

## 9. 红线与运行方式

**红线**：不自动下单/付费；不硬编码凭证；不把 Mock/DryRun/Fallback 冒充真实；无料号时 S 必须保持不可评或诚实扣分；目标值不得写成实测；零第三方依赖；口径变更须单列 `CHANGELOG.md` 与回令，不得静默改断言；快照运行时只读、不联网、不自动更新。

**桌面运行**：双击 `D:\ChipRevive\ChipRevive.exe`（或 `ChipRevive.cmd`）。

**离线全量自检**：
```bash
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud"
env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL -u LCSC_MCP_TOKEN -u LCSC_MCP_REFRESH_TOKEN -u CHIPREVIVE_ALLOW_REAL_WRITE PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py
```

**多代理可执行几何提案**（默认 AutoDeny，显式批准仅改内存 IR）：
```bash
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb --multiagent --approve-geometry --report /tmp/ma.json
```

**回传云端**：直接 `@` 本文件、`chiprevive_return_report_006.md` 与 `chiprevive_all_artifacts_20261228.zip` 即可，无需飞书应用发布。
