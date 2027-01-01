# ChipRevive（芯活）—— 开源工程可复刻性评估与逆向提质智能体

`#嘉立创EDA AI生态热身赛`

> **GitHub 公开仓库**：<https://github.com/hgucyexter/chiprevive-competition-trace>（Public，`main` 分支 + 标签 `v1.1`–`v1.6`、`submission-2026-12-31`）
>
> **参赛赛道**：AI Agent 赛道（独立 Agent / Workflow：13 专家多 Agent DAG + 独立 Critic + HITL + 真实大模型 + 真实供应链 MCP）
> **作品版本**：v1.6（2026-12-30 口径）｜**仓库归档**：2026-12-31
> **一句话**：让沉睡的开源硬件工程，变成能一键复刻的活订单——DRC 告诉你板子能不能造，芯活告诉你能不能复刻、怎么把它救活。

本仓库是赛事完整留痕：**中文 README + 目标验收表 + 5 个可运行测试案例 + 模型接入验证记录 + 真实 API 实测证据 + v1.1–v1.6 历史版本包 + 连续开发提交**。所有数字均来自实测报告或可用仓库内命令复算，**不用目标值冒充实测，不用 Mock/DryRun/Fallback 冒充真实**。

---

## 1. 使用场景与要解决的问题

- **目标用户**：想复刻开源硬件的开发者、开源硬件作者、小批量打样/教学团队、需要评估旧工程 salvage 价值的工程师。
- **要解决的问题**：开源硬件平台上大量工程因**器件停产/缺料号、文档不全、可制造性未知**成为"看得见、做不出"的沉睡资产；传统 DRC 只回答"能不能造"，不回答"**能不能复刻、缺什么、怎么救、救完值多少**"。
- **我们的答案**：ChipRevive 读入真实 PCB 工程（KiCad `.kicad_pcb` 与嘉立创 `.eprj3`），实时接立创商城 MCP 查料 + 真实大模型补文档 + 多 Agent 提修复提案，用可复刻性指数 **RI** 量化前后差距，并在人工审批门控下落盘生产文档与证据。
- **与嘉立创 EDA 的关系**：解析 `.eprj3` 工程与 `.epcb2` 校验；通过官方 `lceda-pro` CLI runner 接真实回写通道——**原理图 Source API 已实测真实回写成功**（2026-12-31，人工批准 + 双门控，`persist ready=true`、`consistent=true`，官方 `format validate` 0 error，证据 `evidence/real_writeback/`）；PCB 画布回写仍未打通，如实披露。**更进一步的「真复刻」已实测（v1.7，2026-12-31）**：一条命令把 `demo_sensor.eprj3` 在 lceda-pro 里重新造出来——新建工程、按立创料号从系统库选真实器件、画导线、导入 PCB、板框、自动布局、自动布线、DRC——**网表逐引脚 100% 等价、DRC 严格模式 0 违规、官方 `format validate` 0 error**；证据与如实披露见 `evidence/repro_board/`。

---

## 2. 核心能力

| 能力 | 做什么 | 实测体现 |
|---|---|---|
| **① 可复刻性评估** | 解析工程 → 接真实供应链 → 按 RI（D 25 / S 35 / M 25 / C 15）评分并给诊断 | `pic_programmer`：63 器件 / 111 网络 / 3 层板 → 终态 RI **98.0**（D25 / S35.0 / M25.0 / C13） |
| **② 文档逆向补全** | 真实 DeepSeek 从网表/BOM 反推 README / BOM / FAB / ASSEMBLY / TEST，通过事实自检后经人审落盘 | **5/5 文档落盘**，`DOC_FACT_MISMATCH=0` |
| **③ 迭代提质与多 Agent** | 13 个专家按 5 阶段 DAG；独立 Critic 结构化 JSON 裁决；HITL；可执行几何提案默认拒绝、显式批准仅写内存 IR | 许愿模式 13 专家；几何提案两态可复现；真实 Critic 拒绝 2 条提案 |
| **④ 真实供应链** | 立创商城 MCP（OAuth 2.0 + PKCE，`mcp:invoke`）逐件实时查料；严格状态 `instock/alt/unknown/eol=0`，严禁用器件值猜料号 | **56/56 BOM 采购件实时 `instock`**，S=35.0；无凭证时诚实降级 S=0 |
| **⑤ 双形态交付** | `cloud/` Python 标准库云端引擎（零第三方依赖）+ `desktop/` 桌面真应用（C 启动器 + tkinter GUI + 真实后端） | 同一引擎两种交付；桌面真实调用 API，不出假画面 |
| **⑥ 嘉立创 EDA 真实回写（原理图 Source API）** | `lceda-pro` CLI 会话 + `real_eda_writeback()`：未批准拒绝；人工批准后真实写原理图并等持久化/一致性屏障 | 2026-12-31 实测 `primitiveId=39f029dee48a47fc` 落盘 `P1.esch2`，`persist ready=true`、`consistent=true`，官方校验 0 error；PCB 画布回写仍未打通 |
| **⑦ 真复刻（v1.7）** | 一条命令把旧工程在嘉立创EDA 重造：新建工程 → 按立创编号从系统库放真实器件 → 画导线 → 网表逐引脚比对 → 导入 PCB → 板框 → 自动布局/布线 → DRC → 官方校验 | `demo_sensor.eprj3` 复刻：3 器件/6 引脚/3 网络**网表 100% 等价**、自动布局 3/3、自动布线 3/3、**DRC passed 0 违规**、官方校验 SCH/PCB **0 error**；证据 `evidence/repro_board/` |
| **⑧ 许愿式智能体复刻（v1.8）** | `WishfulReproAgent`：自然语言许愿 → 真 LLM 规划（`wishful_planner`）→ 真立创 MCP 现货核验 + 真系统库封装/引脚数核验 → 独立 Critic 结构化裁决 → HITL → 几何求解器按真实引脚坐标自动连线 → 执行器 9 步全链 | `demo_sensor` **REPRO_OK**（2027-01-01）：LLM 规划 1 轮通过、Critic 批准、MCP `instock`×2、放件 3/3、自动连线 3/3、**网表 0 差异**、PCB 导入 3 器件、自动布局 3/3、自动布线 3/3、官方校验 0 error、重开复核网表 0 差异 + **DRC 0 违规**；全程 4 分 55 秒；证据 `evidence/wishful_agent/` |

### 2.1 终态 RI 逐维证据（可复算）

> **2026-12-31 真实 EDA 回写实测**：在 lceda-pro V4.1.140 可见会话中运行探针工程 `chiprevive-eda-demo.eprj3`，桌面后端 `real_eda_writeback()` 在**未批准**时抛 `PermissionError` 拒绝；**人工批准**后经原理图 Source API 真实写入审阅注记（`primitiveId=39f029dee48a47fc`），`persist ready=true`、`consistent=true`，且本次 `primitiveId` 已出现在落盘的 `P1.esch2` 中（`ChipRevive-RW` 注记共 8 处），官方 `format validate` **0 error**（1 warning / 1 info）。证据：`evidence/real_writeback/`（README、result.json、终端输出截图、原理图截图、`.esch2` 副本）。同时修复了 `desktop/app/backend.py::real_eda_writeback` 等待屏障调用 `LcedaRunner` 的真实缺陷。**PCB 画布回写仍未打通，不作为可用通道。**

> **2026-12-31 真复刻实测（v1.7）**：`cloud/scripts/repro_board.py` 一条命令在 lceda-pro 里**新建工程**并重造 `demo_sensor`：系统库按立创编号取真实器件（R1/R2=`C25804` 0603 10kΩ、J1=`C124375` 2.54mm 1×2P 排针）→ 放置 + 带网络名导线（VCC/SIG/GND）→ **编辑器网表与源工程逐引脚比对：3 器件 / 6 引脚 / 3 网络，差异 0** → 原理图导入 PCB → 板框 20.32×15.24 mm → 自动布局 3/3 → 自动布线 3/3（5 段走线）→ **严格 DRC passed、0 违规** → 归一化编辑器保存产物（补官方 schema 缺字段 + 修尾记录缺 `|`）→ 官方 `format validate` **SCH 0 error / PCB 0 error** → **重开工程复核网表与 DRC 仍通过**。结果 `REPRO_OK`；证据 `evidence/repro_board/`（含复刻工程 `.eprj3`、报告、实拍截图与如实披露的边界：重开后 PCB 画布渲染异常、当前只覆盖小型单页板）。

> **2027-01-01 许愿式智能体复刻实测（v1.8 REPRO_OK）**：`cloud/src/wishful_repro.py` 的 `WishfulReproAgent` 接到自然语言许愿（"把 demo_sensor 电压分压小板复刻成可直接打样采购的最小板…"）后**自主**完成：真 LLM 规划（`deepseek-chat`，role=`wishful_planner`，1 轮通过，`is_fallback=false`）→ 真立创 MCP 现货核验（`C25804`/`C124375` 均 `instock`）+ 嘉立创 EDA 系统库核验（`getByLcscIds` 真封装 `0603WAF1002T5E`/`HDR-M_2.54_1x2P`）→ 独立 Critic（role=`independent_critic`）结构化裁决批准（5 条证据）→ HITL 批准 → 几何求解器按 `sch_SourcePin.getGeometry` 真实引脚坐标 + 源网表自动连线（3/3 全 `auto=true`，无人工坐标）→ 执行器放件 3/3 → **编辑器网表 vs 源网表逐引脚 0 差异** → PCB 导入 3 器件 → 板框 600×400 mil → 自动布局 3/3（6.4s）→ 自动布线 3/3 网络（5.0s）→ 保存 → schema 补齐 → 官方 `format validate` SCH/PCB **0 error** → **重开复核**：网表再比对 0 差异、PCB 3 器件/5 走线、**DRC passed 0 违规**。`result=REPRO_OK`，全程 4 分 55 秒。证据 `evidence/wishful_agent/`（含报告 JSON、日志、复刻工程 `repro_v39.eprj3/`、如实披露的上游问题与修复）。**与 v1.7 手工规格路径互为独立证据，口径不混用。**

评分公式：`RI = D + S + M + C`（上限 25 / 35 / 25 / 15）。

| 维度 | 实得 / 上限 | 公式与实测依据 |
|---|---:|---|
| **D** 文档完整度 | **25.0 / 25** | `D = 6·README + 6·BOM + 5·FAB + 5·ASSEMBLY + 3·TEST`；5 个真实文件落盘并通过事实自检：README 事实头「63 器件 · 111 网络 · 3 层板」、BOM 63 行、FAB 四类实测数值均与 IR 一致。v1.6 修复：`fab_files` 5 分不再仅内存布尔置位，绑定真实 `FAB.md` 正文；无正文时 D 实得 20.0 |
| **S** 供应链 | **35.0 / 35** | `S = 35 × 现货数 / BOM 采购件数(56)`；sidecar 真核对 39 + 指挥端显式审批 17 = 56/56 → `35×56/56 = 35.0`；未批准态 39/56 → `35×39/56 = 24.4` |
| **M** 可制造性 | **25.0 / 25** | 固定分母 25 + `coverage`；工艺档 `JLCPCB_FR4_1oz_1-2L（2026-12-30）` 只读快照 `sha256_verified`。四类实测零违规：线宽 370 样本 min 0.35mm（门槛 0.10）、间距 157 样本 min 0.64mm（0.10）、钻孔 251 样本 min 0.60mm（0.20）、PTH 环宽 244 样本 min 0.275mm（0.18）；`coverage=1.0` |
| **C** 复杂度 | **13.0 / 15** | `C = 15 − 门槛扣分`：器件 63（未超 80，0）、层叠 3 层命中 `3 层板（+2 门槛）`、SMT 0/63（0）、密度项默认关闭 → `15 − 2 = 13` |
| **合计** | **98.0** | `25 + 35.0 + 25.0 + 13 = 98.0` |

**RI 口径对账（为何 73.0 与「未批准 24.4」不矛盾）**：每次运行含 `initial`（文档落盘前 D=0）与 `final`（落盘后 D=25）两阶段，且有两种审批态：

| 审批态 | 阶段 | D | S | M | C | RI |
|---|---|---:|---:|---:|---:|---:|
| 未批准 39/56 | initial | 0 | 24.4 | 25.0 | 13 | **62.4** |
| 未批准 39/56 | final | 25 | 24.4 | 25.0 | 13 | **87.4** |
| 已批准 56/56 | initial | 0 | 35.0 | 25.0 | 13 | **73.0** |
| 已批准 56/56 | final | 25 | 35.0 | 25.0 | 13 | **98.0** |

`24.4 → 35.0`（+10.6）只动 S（17 条显式审批）；`0 → 25`（+25.0）只动 D（5 文档落盘）；两条变化独立可叠加。原始报告逐字段复算一致。

---

## 3. 目标验收表（赛事要求：中文 README + 目标验收表）

> **完整版见 [`ACCEPTANCE.md`](ACCEPTANCE.md)**（含每个目标的验收标准、证据、复现命令，以及 B 节未达成项/限制披露）。下表为摘要：

| 编号 | 立项目标 | 实测结果 | 结论 |
|---|---|---|---|
| G1 | 可复刻性评估（RI 四维 + 诊断） | 终态 98.0 = D25 + S35.0 + M25.0 + C13；未批准态 62.4 / 87.4 | 达成 |
| G2 | 文档逆向补全并真实落盘 | 5/5 文件落盘（含 `FAB.md`），`DOC_FACT_MISMATCH=0` | 达成 |
| G3 | 真实立创 MCP 供应链查料 | 56/56 实时 `instock`，S=35.0；非采购件 7 个排除 | 达成 |
| G4 | 多 Agent 工作流与可执行几何提案 | 13 专家 5 阶段；默认 `auto_deny` / 显式批准仅写内存 IR | 达成 |
| G5 | 独立 Critic + HITL + 真实回写门控 | `critic_independent=True`；双门控；**2026-12-31 经批准真实回写原理图成功，未批准被拒**；不自动下单/付费 | 达成 |
| G6 | 可制造性 M 维 + 只读工艺快照 | 四类实测零违规 coverage=1.0；四档 `page_exact`；6 类篡改回退 | 达成 |
| G7 | D30 载流/阻抗联立（一阶） | 8 组矩阵 + 联立两态；系数 `assumed=True` | 达成（一阶） |
| G8 | 可复现与质量护栏 | 16 套件 309/309、变异 10/10、Node 0 error；4 离线案例 + 1 真 API 案例 | 达成 |
| G9 | 云端工程 + 桌面真应用 | 真 API 端到端 73.0→98.0、5 文档、56/56 现货、`real_api` 双真 | 达成 |
| G10 | 模型接入与兼容性（至少 1 家） | DeepSeek `deepseek-chat` 实测通过（1 家）；多厂商未实测不计数 | 达成基线 |
| G11 | 真复刻：在嘉立创EDA 里重造一块板（v1.7 手工规格 + **v1.8 智能体链路**） | `demo_sensor` → 新工程/真实料号/导线/PCB/板框/自动布局布线；网表 100% 等价、DRC 0 违规、官方校验 0 error | 达成（两条路径均 REPRO_OK：v1.7 手工规格 + v1.8 `WishfulReproAgent` 端到端；小型单页板；如实披露画布渲染需前台窗口的边界） |

**如实披露的主要限制**（完整 7 条见 `ACCEPTANCE.md` §B）：`FAB.md` 不是 Gerber/Excellon 实体（严格口径 D=20.0、RI=**93.0**）；lceda-pro PCB 画布回写未打通；D30 为一阶经验假设非板厂认证；多模型兼容仅实测 1 家。

---

## 4. 安装步骤

| 项 | 要求 | 说明 |
|---|---|---|
| Python | **3.11 及以上** | 核心代码只用标准库，**零第三方依赖，无需 `pip install`** |
| 操作系统 | Windows / macOS / Linux | 离线案例 1–4 跨平台；案例 5 使用 Windows 桌面后端 |
| Node.js（可选） | 18+ | 仅官方格式校验器需要；不影响案例 1–5 |
| 凭证 | 案例 1–4 **不需要**；案例 5 需要 | 离线案例自动清除 `LLM_*` / `LCSC_*` / `CHIPREVIVE_ALLOW_REAL_WRITE`，保证确定性；仓库不含任何密钥 |

```bash
git clone https://github.com/hgucyexter/chiprevive-competition-trace.git
cd chiprevive-competition-trace
# 无需 pip install；验证环境：
python --version        # >= 3.11（Windows 可用 py -3；macOS/Linux 用 python3）
```

---

## 5. 测试案例（≥3 个可运行案例；安装、运行命令、预期结果）

> 完整说明见 [`docs/TEST_CASES.md`](docs/TEST_CASES.md)。一键运行：

```bash
python cases/run_cases.py          # 离线 4 案例，无需任何凭证，跨平台，约 16 秒，预期全部 [PASS]
python cases/run_cases.py --real   # 追加案例 5（需自备凭证，Windows；未配置则 [SKIP]）
```

| 案例 | 运行命令（仓库根目录） | 预期结果（退出码 0 = 通过） |
|---|---|---|
| **1 · 离线全量护栏** | `python cases/case1_guardrail.py`（内部执行 `cloud/tests/run_all.py`，凭证隔离） | 标准输出末尾 `全部 15 个 Python 套件通过，预期用例累计：298`；约 9–12 秒 |
| **2 · 多代理几何提案两态** | `python cases/case2_geometry_approval.py` | 默认：`geometry_approval="safety_default:auto_deny"`、trace 含 `denied:`、`writes=0`、无 `GEOMETRY_APPLIED_IN_IR`；显式批准：`"explicit:auto_approve_in_memory_ir"`、`IR_GEOMETRY_APPLIED:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm`、`writes=1`、`initial=final=38.0`（不虚增、仅内存 IR） |
| **3 · 许愿模式 13 专家** | `python cases/case3_wishful_experts.py` | 命令行 `许愿模式：13 专家 \| critical 1 \| warning 4 \| RI 38.0`；报告 `expert_count=13`、`len(results)=13`、`stages=['design','simulate','layout','review','transform']`、`n_critical=1`、`n_warning=4`、`replicability.ri=38.0` |
| **4 · 异常处理：无凭证降级** | `python cases/case4_supply_degradation.py` | 命令行 `查料状态: 降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）`、`RI: 38.0 -> 63.0（需补全/替代）`；报告 `S=0.0`（不伪造现货）、`D=25`、诊断 `LCSC_SUPPLY_UNAVAILABLE` |
| **5 · 真 API 端到端（可选，需凭证）** | `python cases/case5_real_api.py` | `real_api={'llm': True, 'lcsc': True}`；`final.ri=98.0`（D25/S35.0/M25.0/C13）、`initial.ri=73.0`；56/56 `instock`；5 文档真实落盘（README/BOM/FAB/ASSEMBLY/TEST）；`partno.injected=56/63`；`critic_independent=True`；`DOC_FACT_MISMATCH=0`；约 40–110 秒 |

**案例 1–4 完全离线、确定性、无需凭证**；案例分析脚本在 `cases/`，可直接阅读断言逻辑。案例 5 的已归档实测证据：`evidence/real_api/20261230_195509_pic_programmer.json` 与 `evidence/real_api/docs_20261230_195449/`（无需重跑即可核对）。

---

## 6. 模型接入与验证记录（赛事要求：至少验证一家厂商）

> 完整版见 [`docs/MODEL_VERIFICATION.md`](docs/MODEL_VERIFICATION.md)。

| 厂商 | 模型名称及版本 | 接入方式 | 是否实测通过 | 计入家数 |
|---|---|---|---|---|
| **DeepSeek** | `deepseek-chat`（官方 API 模型 ID，经 `LLM_MODEL` 指定） | OpenAI 兼容 API：`LLM_BASE_URL=https://api.deepseek.com/v1` | ✅ 是（2026-12-30 实测，2026-12-31 `case5` 复验） | **1** |
| 其他 OpenAI 兼容厂商 | —— | 同一接入层可配置 | ❌ 未实测 | 0（不虚报） |

- **同版本、同样例**：`pic_programmer.kicad_pcb` + sidecar 39 条 + 显式审批 17 条；预期结果与运行命令见 `docs/MODEL_VERIFICATION.md` §1；归档报告 `evidence/real_api/20261230_195509_pic_programmer.json`（`real_api.llm=true`、`is_fallback=False`、`critic_independent=True`）。
- **换厂商复验**：保持版本不变，仅替换 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`，运行 `python cases/case5_real_api.py` 并把新报告存入 `evidence/real_api/`；同一家厂商只计一次，只登记实测通过者。

---

## 7. 开发记录（真实、连续的 Commit）

> 完整说明与逐提交哈希见 [`docs/DEV_RECORD.md`](docs/DEV_RECORD.md)；查看：`git log --reverse --date=short --format="%h %ad %s"`。

项目在赛事期间（2026-12-28 起）于本地工作区按指挥单 001–006 迭代开发，每个版本均形成不可变工程包（`dist/`）与回令（`docs/return_reports/`）。GitHub 仓库于 2026-12-31 建立时，将 v1.1–v1.6 各版本快照按**其原始形成时间**回填为历史提交（每个提交内容 = 对应版本 `cloud/` 快照 + 当时回令；可解压 `dist/` 对照校验），2026-12-31 之后的变更均为实时提交：

| 日期 | 提交 / 版本 | 主要内容 |
|---|---|---|
| 2026-12-28 启动 / 12-29 固化 | v1.1 / 001 | 基线复验；真实 MCP 3 处契约修补；接入 DeepSeek / 立创 MCP / lceda-pro；9 套件 143/143 |
| 2026-12-29 | v1.2 / 002 | D1–D31 满级回升；独立 Critic + HITL；文档真落盘 + 事实自检；10 套件 214/214 |
| 2026-12-30 | v1.3 / 003 | 专家层可执行几何提案（内存 IR）；真实料号 sidecar 38/63；11 套件 239/239 |
| 2026-12-30 | v1.4 / 004 | S 维排除非采购件 + 显式审批 17 条 → 56/56、S=35.0；只读能力快照；12 套件 264/264 |
| 2026-12-30 | v1.5 / 005 | 修快照 3 处真实缺陷；四档 `page_exact`；D30 8 组矩阵 + 载流/阻抗联立；13 套件 284/284 |
| 2026-12-30 | v1.6 / 006 | 补 `FAB.md` 真实落盘消除占位满分；真 API 56/56、5 文档、RI 73.0→98.0；**14 套件 290/290** |
| 2026-12-31 | 赛事留痕 | `#嘉立创EDA AI生态热身赛` 话题、目标验收表、5 个可运行案例、模型验证记录、视频脚本与提交清单 |
| 2026-12-31 | 仓库公开 | 创建 GitHub 公开仓库并推送 `main`、标签 `v1.1`–`v1.6`/`submission-2026-12-31`；回填仓库地址与提交清单状态 |
| 2026-12-31 | v1.7 真复刻 | `scripts/repro_board.py`：一条命令在 lceda-pro 新建工程重造 `demo_sensor`（真实料号 C25804/C124375、导线、PCB 板框、自动布局/布线、DRC、官方校验）；网表 100% 等价、DRC 0 违规；修读取器层数误算（34→2）；`15 套件 298/298` |
| 2027-01-01 | **v1.8 智能体链路 REPRO_OK** | `src/wishful_repro.py` `WishfulReproAgent` 端到端：LLM 规划→MCP 现货+系统库核验→独立 Critic→HITL→几何求解器自动连线→执行器 9 步；v39 一把过（放件 3/3、连线 3/3 全 auto、网表 0 差异、布局布线 3/3、校验 0 error、重开 DRC 0 违规），全程 4 分 55 秒。攻坚修复 3 项上游问题：CLI 回执 120s 必超时改以编辑器器件数判定（`editor_state_polled`）、`lc stop` 不杀进程树致脏主进程挂死改 taskkill 全杀、JS_ENSURE 加 4 次重试；离线护栏固化边界 6 清凭证；`16 套件 309/309`；证据 `evidence/wishful_agent/` |

> 透明说明：受限于 GitHub 账号于 12-31 才建立，v1.1–v1.6 的提交是在 12-31 一次性回填入库（author/committer 时间取各版本真实形成时间），并非在 12-28～12-30 期间逐日推送；原始版本包、回令与报告时间戳均可交叉验证。此后所有提交均为实时提交。

---

## 8. 功能演示视频（赛事要求：必须提交）

- **录制脚本与分镜**：[`docs/VIDEO_SCRIPT.md`](docs/VIDEO_SCRIPT.md)（含使用场景、操作演示、条件变化/异常处理、完成情况、复现方法五要素与录制检查清单）。
- **发布链接**：<!-- 发布后把下一行替换为真实链接 --> 待发布后回填（视频发布时标题/简介须完整保留 `#嘉立创EDA AI生态热身赛`）。
- **视频内容必须基于真实程序操作与真实输出**，不得剪辑伪造；录制完成后把链接填回本节并提交 commit。

---

## 9. 仓库结构

```
chiprevive-competition-trace/
├── README.md                     ← 本文件（中文 README，含参赛话题）
├── ACCEPTANCE.md                 ← 目标验收表（A 类达成 + B 类限制披露）
├── TIMELINE.md                   ← 逐日 / 逐指挥单留痕时间线
├── LICENSE                       ← MIT 开源许可证（含第三方边界说明）
├── cases/                        ← 5 个可运行测试案例 + 一键 run_cases.py（纯标准库）
├── cloud/                        ← 云端/CLI 引擎源码（v1.8 终态，与 dist zip 同源，可读可跑）
│   ├── src/                      ←   核心引擎（评分/供应链/多智能体/几何/wishful_repro 智能体）
│   ├── scripts/                  ←   可执行入口（repro_board.py 真复刻执行器等）
│   ├── tests/                    ←   16 套件 309 项离线护栏 + run_all.py
│   ├── data/samples/             ←   demo_sensor / pic_programmer 教学样例工程
│   └── docs/known_boundaries.md  ←   已知边界清单
├── desktop/                      ← 桌面真应用（ChipRevive.exe 启动器 + tkinter 三栏 IDE GUI）
│   ├── ChipRevive.exe/.cmd       ←   C 原生启动器（找系统 Python 拉起 GUI）
│   ├── app/                      ←   gui.py（工程树/预览/报告侧栏/许愿式开发页签）+ backend.py + realview.py
│   ├── core/ adapters/           ←   桌面侧引擎封装
│   ├── scripts/ tests/           ←   复刻执行器副本与桌面护栏
│   └── data/                     ←   运行时生成（不入库；见 desktop/data/README.md）
├── docs/
│   ├── 00_PROJECT_STATUS.md      ← 自包含项目总览（结论/口径/实测/边界/红线）
│   ├── CHANGELOG.md              ← v1.1–v1.8 逐项改动与口径变更
│   ├── TEST_CASES.md             ← 安装步骤 / 运行命令 / 各案例预期结果
│   ├── MODEL_VERIFICATION.md     ← 模型接入与兼容性验证记录（DeepSeek）
│   ├── DEV_RECORD.md             ← 开发记录与逐提交对应关系
│   ├── REPO_GUIDE.md             ← 仓库结构详解与快速上手导航（详版）
│   ├── VIDEO_SCRIPT.md           ← 演示视频分镜脚本与录制清单
│   ├── SUBMISSION_CHECKLIST.md   ← 赛事提交要求逐条对照
│   ├── wishful_agent_REPRO_OK_v39.md ← 许愿式智能体端到端 REPRO_OK 完整战报
│   ├── return_reports/           ← 001–006 六份回令
│   ├── checkpoints/              ← 各版本断点交接单
│   └── wiring/                   ← 本地接线报告、飞书澄清说明
├── evidence/                     ← 全部实测证据（原始 JSON / 截图 / 工程 / SHA256 清单）
│   ├── real_api/                 ← 真 API 报告 JSON/MD + 5 个落盘文档快照
│   ├── approval_off/             ← 未批准态（39/56）报告，用对照 S=24.4
│   ├── partno/                   ← 料号审批候选与真 MCP 核对证据
│   ├── real_writeback/           ← 原理图 Source API 真实回写证据（2026-12-31 打通）
│   ├── repro_board/              ← v1.7 手工规格真复刻证据（REPRO_OK）
│   ├── wishful_agent/            ← v1.8 智能体链路端到端 REPRO_OK 证据（含复刻工程实体）
│   └── SHA256SUMS.txt            ← dist/docs/evidence 全部文件 SHA256 清单
└── dist/                         ← v1.1–v1.8 八个版本工程包（不可变归档，git 历史同源）
```

> `cloud/README.md` 是项目起点（v1.0）的说明快照，其中的旧数字（如 119 项）已被后续版本取代；**最新口径以本 README、`ACCEPTANCE.md` 与 `docs/00_PROJECT_STATUS.md` 为准**。评委与开源读者建议从 `docs/REPO_GUIDE.md` 进入——它是全仓库的详版导航。

---

## 10. 证据与校验

| 证据 | 位置 |
|---|---|
| v1.6 真 API 报告（逐维 `sub`、`supply_map`、`partno`、`diagnostics`、`capability_snapshot`） | `evidence/real_api/20261230_195509_pic_programmer.json` / `.md` |
| 5 个落盘文档快照（README/BOM/FAB/ASSEMBLY/TEST） | `evidence/real_api/docs_20261230_195449/` |
| 未批准态对照（S=24.4，RI initial 62.4 / final 87.4） | `evidence/approval_off/20261230_180142_pic_programmer.json` / `.md` |
| 料号审批候选与真 MCP 核对记录 | `evidence/partno/` |
| **真实 EDA 原理图回写证据**（批准/拒绝两态、终端输出、原理图画面、`.esch2` 副本） | `evidence/real_writeback/` |
| **真复刻证据（v1.7）**：复刻工程 `ChipRevive 复刻板.eprj3/`、`repro_report.json`（网表/DRC/校验/schema 修复计数）、运行中实拍截图与如实披露 | `evidence/repro_board/`（说明见该目录 `README.md`）；运行命令 `cloud/scripts/repro_board.py`，离线复核 `cloud/tests/test_v17.py` |
| 全仓校验和（53 项：dist 6 + docs 19 + evidence 28） | `evidence/SHA256SUMS.txt`（根目录执行 `sha256sum -c evidence/SHA256SUMS.txt`） |
| 历史版本包（不可变） | `dist/chiprevive_cloud_v1.1…v1.6_*.zip` |
| 逐版本改动与口径变更（无静默改断言） | `docs/CHANGELOG.md` |
| 自包含项目总览（全部 10 条边界与红线） | `docs/00_PROJECT_STATUS.md` |
| 逐日时间线 | `TIMELINE.md` |

**版本包 SHA256**：

| 包 | 大小 (B) | SHA256 |
|---|---:|---|
| `chiprevive_cloud_v1.6_20261230.zip` | 600,120 | `4b64fb6b1fe1d362f86115da92af812138756beeb820a01504e7771efb0ae573` |
| `chiprevive_cloud_v1.5_20261230.zip` | 595,377 | `39fb3275c5c42235e99b4a9c7f12195ae5cd373053b737a2dd318bacd4d8134a` |
| `chiprevive_cloud_v1.4_20261230.zip` | 586,575 | `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2` |
| `chiprevive_cloud_v1.3_20261230.zip` | 562,983 | `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6` |
| `chiprevive_cloud_v1.2_20261229.zip` | 496,498 | `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f` |
| `chiprevive_cloud_v1.1_20261228.zip` | 458,697 | `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22` |

> 保真说明：`cloud/` 为 v1.6 zip 解压后的可浏览源码，**仅 1 处**把 `reports/pic_programmer_candidates.txt` 首行本机绝对路径脱敏为相对路径，其余逐字节一致；原样归档以 `dist/chiprevive_cloud_v1.6_20261230.zip` 为准。

---

## 11. 已知边界与限制（全部 11 条，来自 `docs/00_PROJECT_STATUS.md` §7 + v1.7 复刻实测）

1. **编辑器工程索引格式**：lceda-pro V4.1.140 文件夹工程索引为格式化 JSON，解析记 `EPRJ3_BAD_INDEX_VERSION` 诊断；不影响评分，容错解析并披露。
2. **真 LLM 输出非逐字节一致**：确定性验收在无凭证隔离环境做（`FallbackLLM` 逐字节一致）；真 LLM 输出标注 `is_fallback=False`。
3. **自动查料降级**：无 `LCSC_MCP_TOKEN` 时 S 记 0 并记 `LCSC_SUPPLY_UNAVAILABLE`，不伪装查到现货；不自动下单、不自动付费。
4. **PCB 画布回写未打通**：lceda-pro V4.1.140 的保存产物与行式 codec 不兼容（`SCHEMA_REQUIRED`）；PCB 画布回写如实不作为可用通道。**2026-12-31 已实测打通原理图 Source API 真实回写**（真实写入审阅注记、落盘、官方校验 0 error，见 `evidence/real_writeback/`）；两块能力不同，不混为一谈。
5. **样例板 KiCad 解析诊断**：`clearance`/`outline` 非数值产生 2 条 `KICAD_BAD_NUMBER`，容错解析、不阻断、不改输入。
6. **离线测试须凭证隔离**：本机注入真实凭证时须在子进程清除 `LLM_*`/`LCSC_*`/`CHIPREVIVE_ALLOW_REAL_WRITE` 再跑离线套件（`cases/run_cases.py` 已自动处理）。
7. **无料号工程 S 维诚实不可评**：只认真实 `lcsc`/`mpn`，无料号记 `UNRESOLVED_NO_PARTNO`。
8. **样例料号 sidecar 覆盖边界**：39 条经真 MCP 严格核对；7 个非采购件排除；17 个仅经指挥端显式批准（`approved_by + reason + 真实现货`）才注入，未批准一律 `unknown`。
9. **能力快照与 D30 一阶模型边界**：快照 sha256 只保证只读完整性，**非密码学签名**；D30 散热/耦合系数为一阶经验假设（`assumed=True`），非场求解、非板厂认证，高速/大电流板须以场求解器与实测阻抗条/热仿真复核。
10. **制造文件实体边界**：`FAB.md` 不含 Gerber/Excellon 实体文件，须由 EDA 导出，本引擎不伪装已生成；严格口径下该项扣 5 分，终态 RI=**93.0**（未批准 final=82.4）。
11. **真复刻边界（v1.7 手工规格 + v1.8 智能体链路实测）**：目前只跑通**小型单页板**（`demo_sensor` 3 器件/3 网络）；布局布线用 lceda-pro 内置自动引擎，不是自研布线器；复刻工程未含 Gerber。智能体链路（v1.8）的三项上游问题已查明并修复、且修复后 REPRO_OK：① CLI `invoke` 回执 120s 必超时但导入实际完成 → 以编辑器 PCB 真实器件数判定（`editor_state_polled`，报告如实标注）；② `lc.cli("stop")` 不杀 Electron 进程树，多轮失败后脏主进程挂死项目数据 API → 复跑前 taskkill 全杀；③ 冷启动后立即打开新工程 render 偶发未就绪 → JS_ENSURE 4 次重试 + 弹窗兜底。另：编辑器仅 `getCurrentRenderedAreaImage` 一条图像通道（原型链枚举确认无 export/screenshot API），窗口被完全遮挡时 Electron 暂停渲染返回静止黑帧，**画布截图需窗口真实前台**（GUI 场景实测可用，演示视频含真实画面）；工程数据以文件与 API 读数为准。

---

## 12. 红线与口径（不可静默更改）

- **不**自动下单/付费；**不**硬编码凭证；**不**把 Mock/DryRun/Fallback 冒充真实；**不**把目标值写成实测；**零**第三方依赖。
- 供应链统一访问器 `supply_by_ref(ir, supply)`；严禁用器件值 `comp.value` 当料号（v1.1 模糊查料的虚高 S 已作废）。
- 写操作先独立 Critic（结构化 JSON 裁决，解析失败保守拒绝）、再 HITL；真实回写另需 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`；不自动改文件、专家几何提案默认 `AutoDeny` 且仅写内存 IR。
- 口径变更须单列 `CHANGELOG.md` 与回令，不静默改断言；能力快照运行时只读、不联网、不自动更新。

---

## 13. 参赛话题与声明

- 统一参赛话题：**`#嘉立创EDA AI生态热身赛`**（本 README 与演示视频发布简介均须完整保留；请勿删除或改写）。
- 作品为赛事期间新立项开发（2026-12-28 起），源码与开发记录公开于本 GitHub 仓库，评审期间保持可访问。
- 说明：本仓库归档由本地工作区交付件整理生成；所有版本包、报告与文档的原始 SHA256 见 `evidence/SHA256SUMS.txt` 与 `docs/00_PROJECT_STATUS.md` §6。

---

## 14. 开源许可

- 本仓库以 **MIT License** 开源（见根目录 [`LICENSE`](LICENSE)）。
- 覆盖范围：`cloud/`、`desktop/`（含 `ChipRevive.exe` 启动器）、`cases/`、`docs/`、`evidence/`（含复刻工程 `repro_v39.eprj3`）、`dist/` 八个版本包；样例工程同样按 MIT 开源。
- 第三方边界：运行时在线服务（DeepSeek API、立创商城 MCP、嘉立创 EDA 专业版）归各自权利人所有，本仓库不含其代码与密钥，凭证一律不入库。
- 二次开发请遵守 `README.md` §12 红线与 `docs/REPO_GUIDE.md` §6 贡献者须知；仓库导航见 `docs/REPO_GUIDE.md`。

`#嘉立创EDA AI生态热身赛`
