# ChipRevive 指挥单 002 回令（满级回升 · 致指挥端）

- 回令编号：002
- 日期：2026-12-29
- 执行方：workbuddy（本机 Windows 执行端；桌面安装版 `D:\ChipRevive` 与活代码主线 `chiprevive_cloud/` 同步）
- 对应单据：ChipRevive 指挥单 002（满级回升）
- 结论：**D1–D31 全部完成**（P0 11 项、P1 15 项、P2 5 项），类别甲 J1–J5 已用真实 API 实测复核；全量护栏 214/214、变异 10/10 KILLED、Node 2 夹具 `ok=true`

---

## ① 本批任务逐条状态

### P0（11 项，全部完成）

| 编号 | 状态 | 实测摘要 |
|---|---|---|
| D1 | 完成 | 新增 `supply_by_ref`/`supply_stats`，`ref`/`lcsc`/`mpn` 统一可查；两器件全现货 S=35.0、一停产 17.5；`transform_experts` 共用访问器 |
| D2 | 完成 | `Documents.content` 承载真实正文、`fact_check` 事实自检、`persist` 人审落盘 4 文件；桌面真 API 实测 README/BOM/ASSEMBLY/TEST 全部落盘 |
| D4 | 完成 | `Change.payload` 结构化几何提案，目标线宽由 `solver.required_width` 实算（2A/1oz/ΔT10 = **0.781 mm**，目标推算 0.78 一致）；`_apply_geometry` 真改 IR 并重算 M；无电源网络记 `NO_POWER_NETWORK_GEOMETRY` |
| D5 | 完成 | `refine`/`run_pipeline`/`MultiAgentOrchestrator.refine` 三处 supply 同口径，`refinement.start_ri == initial.ri` |
| D6 | 完成 | 只查真实料号；`pic` 63 条 `UNRESOLVED_NO_PARTNO`、S 明细「63 器件无料号，S 不可评」，桩断言查询参数不含器件值 |
| D9 | 完成 | 结构化 JSON 裁决 + 解析失败保守拒绝；桌面真跑 `CRITIC_REJECTED_CHANGE` **4 条**，坏方案被实际拦下 |
| D10 | 完成 | 缺省自动构造独立角色实例（`independent_critic` 温度 0.0），`critic_independent=True` 入报告；拒批时 writer 操作 0 条 |
| D11 | 完成 | `dry_run` 只登记不审批；真实提案经 HITL 批准才写，拒批记 `WRITE_DENIED_BY_HITL` 且不中断链路 |
| D13 | 完成 | 固定分母 25 + `coverage` 披露；`demo_sensor` M 25.0→**18.0**（D14 补间距后，coverage=0.72），不再是「缺类白拿满分」 |
| D17 | 完成 | 仿真优先取实测网络线宽；`pic` SIM-01 仍 critical，但 `assumed=False`，证据追到 `/pic_sockets/VCC_PIC` 0.35 mm（2A 容量 1.12A），不再是默认参数产物 |
| D24 | 完成 | `Change.key` 幂等键 + `submitted` 去重，重复记 trace `duplicate-skipped`；5 轮 apply 次数 ≤ 变更种类数 |

### P1（15 项，全部完成）

| 编号 | 状态 | 实测摘要 |
|---|---|---|
| D3 | 完成 | `DOC_ITEMS` 6+6+5+5+3=25，D 满分 25（选择补分值而非归一化，保持扣分语义不变） |
| D7 | 完成 | 6 种库存字段族 + `data.*` 嵌套覆盖；`unknown N` 进 S 明细 |
| D8 | 完成 | 校验 `product_code` 差异与可购状态，同料号不算 alt |
| D12 | 完成 | 新增 `--multiagent` / `run_multiagent_pipeline`；CLI 实跑产出 `dag_layers=5`、`trace=11`、`critic_independent=True` |
| D14 | 完成 | eprj3 同层铜箔/焊盘 AABB 近似间距；`demo_sensor` `clearances_mm` 从 0 条变为已评估 |
| D15 | 完成 | KiCad 设计规则值单独存 `design_rule_clearances_mm`，实测焊盘间距入 `clearances_mm`；`pic` 样本 2→**157 处** |
| D16 | 完成 | 3 档 profile 带 `fetched_at`；`select_profile(3)` 选 4L+ 档；新增 `scripts/fetch_capabilities.py` 离线刷新快照（运行时只读） |
| D18 | 完成 | `LCSCSupply` 支持注入 `governed` 客户端，校准读工具动态注册 allowlist，启用熔断与参数校验 |
| D19 | 完成 | 401→refresh→重试成功（`refresh_count=1`）；429 指数退避序列 `[0.2, 0.4]`；多段 SSE 拼接解析成功 |
| D20 | 完成 | `apply()` 等待 `waitForPersistReady` + `waitForAllDocsConsistent`，否则抛「已提交未确认」且不进 operations |
| D21 | 完成 | `write_project` 支持 `verifier` 写后重读语义校验，不一致判失败并保留 `last_good_operations` 补偿状态 |
| D22 | 完成 | 报告 `diagnostics` 汇总 reader/lcsc/upgrade；v1.1 已落地，v1.2 复核 `pic` 报告 9 条含 `KICAD_BAD_NUMBER×2` |
| D23 | 完成 | `--auto-supply` v1.1 已落地，v1.2 CLI 复跑 `exit=0`、降级提示、RI 38.0→63.0 |
| D25 | 完成 | 文档落盘必经人审；无 hitl 时 0 文件落盘、内存置位保持基线；桌面 GUI 显式点击「运行真实流水线」作为本次人审授权 |
| D26 | 完成 | `Proposal` 增 `approved/dimension/key`；`RealCLIWriter.apply` 对缺字段给 `WRITE_CONTRACT_UNSUPPORTED` |

### P2（5 项，全部完成）

| 编号 | 状态 | 实测摘要 |
|---|---|---|
| D27 | 完成 | `CircuitBreaker.adaptive_from` 由 P95 延迟与错误率推导参数，默认值不变 |
| D28 | 完成 | `ComplexityProfile` 阈值数据化 + 可注入密度项；默认档结果与现状逐字节一致 |
| D29 | 完成 | KiCad 无法判定封装归 `unknown` 并记 `KICAD_UNKNOWN_MOUNT`（`pic` 7 个）；eprj3 缺封装索引记 `EPRJ3_UNKNOWN_MOUNT` |
| D30 | 完成 | 增 IPC-2152 查表校核与 `capacity_range` 区间、带状线/差分阻抗；1mm/1oz/ΔT10 仍 2.39 A |
| D31 | 完成 | `trace` 记录真实步骤前后 RI，不再恒 0 |

### 类别甲 J1–J5 真实环境复核

| 编号 | 复核结果 |
|---|---|
| J1 | DeepSeek `deepseek-chat` 真实调用，`is_fallback=False`，README 为真实自然语言正文（非模板串） |
| J2 | 立创 MCP `search_components` / `find_alternatives` 真实校准成功；因 D6 无料号工程不再虚报映射（诚实降级） |
| J3 | `CHIPREVIVE_ALLOW_REAL_WRITE=1` + runner 门控保留；编辑器会话未连接时界面标黄，不冒充成功 |
| J4 | 3 处契约补丁保持有效，真实工具名校准通过 |
| J5 | 401 不再裸抛：D19 已接入 `TokenProvider.refresh_token()` 重试 |

---

## ② 改动文件清单

### 代码（工程内相对路径）

| 文件 | 一句话原因 |
|---|---|
| `src/board_ir.py` | `Documents.content`、`Net/Component.min_width_mm`、`Component.mpn`、`design_rule_clearances_mm` |
| `src/scoring.py` | D1 统一访问器 `supply_by_ref`/`supply_stats`、D3 D 维满分 25、D7 unknown 披露、D28 复杂度 profile |
| `src/docgen.py` | D2 正文写 IR、事实自检 `fact_check`、人审落盘 `persist` |
| `src/repair.py` | D2/D4/D5/D10/D24/D25：结构化几何提案、supply 贯通、独立 Critic、幂等键、文档人审 |
| `src/lcsc.py` | D6 只用真实料号、D7 字段族扩展、D8 替代收紧、D18 治理客户端接入 |
| `src/mcp_client.py` | D19 重试退避、401 refresh、SSE 聚合 |
| `src/mcp_gov/circuit_breaker.py` | D27 自适应阈值推导 |
| `src/multiagent/critic.py` | D9 结构化 JSON 裁决与保守拒绝 |
| `src/multiagent/orchestrator.py` | D5/D10/D11/D12/D31：真 Critic、治理反转修正、收敛判定、真实 trace |
| `src/experts/base.py` | D26 `Proposal` 契约补齐 |
| `src/experts/transform_experts.py` | D1 改用 `supply_by_ref` |
| `src/experts/board_experts.py` | D17 实测网络线宽 + 情景假设标注 |
| `src/experts/review_experts.py` | D17 SI-PI 追到实测网络 |
| `src/process_capability/m_score.py` | D13 固定分母 25 + coverage |
| `src/process_capability/rules.py` | D16 多档 profile、版本化快照只读加载 |
| `src/readers/kicad_reader.py` | D4 逐网络线宽、D15 实测间距、D29 诚实 unknown |
| `src/readers/eprj3_reader.py` | D14 AABB 近似间距、D29 缺封装索引诊断 |
| `src/solver.py` | D30 IPC-2152 互校、带状线/差分阻抗 |
| `src/writers/real_writer.py` | D20/D21/D26 apply 等待语义、写后校验与契约错误码 |
| `src/llm_client.py` | D10 角色化独立实例 |
| `src/orchestrator.py` | D5/D12/D22/D23 supply 贯通与 `--multiagent` |
| `scripts/fetch_capabilities.py` | D16 离线刷新工艺能力快照（带 sha256） |
| `app/backend.py` | 桌面版同步 D2/D5/D6/D10/D22/D25 真 API 链路 |

### 测试与文档

| 文件 | 一句话原因 |
|---|---|
| `tests/test_v12.py` | 新增 71 项覆盖 D1–D31 的离线回归 |
| `tests/run_all.py` | 纳入第 10 套件，总入口 214 项 |
| `tests/mutation_test.py` | M9 片段随 D26 契约同步；固定凭证隔离 |
| `tests/run_tests.py`、`test_process_capability.py`、`test_multiagent.py`、`test_lcsc_contract.py`、`test_v11.py` | 7 处口径同步（见下） |
| `CHANGELOG.md` | 登记 v1.2 全部改动与口径变更 |
| `docs/known_boundaries.md` | 新增边界 7（无料号工程 S 诚实不可评） |
| `docs/runbook.md` | §7 验收清单更新为 10 套件 214 用例 |
| `reports/pic_programmer_report.json`、`reports/pic_programmer_wishful.json` | 按 v1.2 重生成；v1.1 旧样本移入 `reports/archive/` |

### 口径变更单列（原断言 / 新断言 / 理由）

1. `run_tests.py` T2：`final_ri == 61` → `== 63`；D3 D 满分 23→25。
2. `test_process_capability.py` P2：`len(profs) == 1` → `>= 2`；D16 多档 profile。
3. `test_process_capability.py` P9：仅孔判 `25.0` → 孔+环宽判 `11.0` + `coverage=0.44`；D13 固定分母 25、缺类记 0。
4. `test_multiagent.py` A6：`_FakeModel.chat` 返回 `"ok"` → 结构化 approve JSON；D9 解析失败保守拒绝。
5. `test_multiagent.py` A12：`start_ri == final_ri` → `final_ri >= start_ri` 且 trace 前后非恒 0；D12/D31 修正。
6. `test_lcsc_contract.py` C10–C13：`_ir()` 补 `lcsc='C2906982'`；D6 禁止器件值查料，诊断断言语义不变。
7. `test_v11.py` V3/V4/V5/V7/V8：demo RI `40.0/63.0` → `33.0/58.0`；D13 固定分母 + D14 补间距后 M=18.0（coverage=0.72）。

以上 7 处均为 D1–D31 直接要求的口径同步，其余 116 项既有断言未改动。

---

## ③ 验证数字

### 护栏

| 项目 | 实测 |
|---|---|
| Python 全量 | **10 套件 214/214**（14+48+6+10+18+13+10+14+10+71），凭证隔离口径 |
| 确定性 `cmp` | 连续两次 `tests/run_all.py` 输出 **逐字节一致** |
| 变异测试 | **10/10 KILLED**（M1–M10 全列出） |
| Node `validate-source.js` | 2 个 `.epcb2` 夹具均 `ok=true`、`error=0`、`warning=0` |
| 卫生 | 零第三方依赖、无密钥落盘、工作树无 `__pycache__`/`.git`/`_backup`/临时文件 |

### 离线样本 RI（v1.2 实跑，目标值与实测值区分）

| 样本 | initial RI | final RI | D/S/M/C（final） | M 明细关键行 |
|---|---:|---:|---|---|
| `pic_programmer.kicad_pcb` | 38.0 | **63.0** | 25 / 0 / 25.0 / 13 | `coverage=1.0`；线宽 370、间距 **157**、孔 251、环宽 244，全过门槛 |
| `demo_sensor.eprj3` | 33.0 | **58.0** | 25 / 0 / 18.0 / 15 | `coverage=0.72`（18/25）；孔+环宽+间距已评估，线宽未评估记 0 |

- `pic` 报告 `diagnostics`：**9 条**，`KICAD_BAD_NUMBER`×2、`KICAD_UNKNOWN_MOUNT`×7。
- `demo_sensor` M 覆盖率：**0.72**（原 D13 目标推算 0.44 未含 D14 补间距；叠加 D14 后实测 0.72，属真实提升）。
- `pic` final RI 63.0 与 D3 推算 61→63 一致；`demo` initial 33.0（D13 推算 26.0 未含 D14，D14 补间距 +7 → 33.0），final 58.0（33+25）。

### 桌面真 API 端到端（DeepSeek + 立创 MCP，2026-12-29 18:54–18:55）

- `real_api = {'llm': True, 'lcsc': True}`，耗时 48.6 s
- `pic`：**38.0 → 63.0**，D=25、S=0.0（63 器件无料号，诚实不可评）、M=25.0、C=13
- 文档落盘 4 个真文件：`README.md` / `BOM.md` / `ASSEMBLY.md` / `TEST.md`（DeepSeek 真实正文 + 事实头「63 器件 · 111 网络 · 3 层板」）
- `critic_independent=True`，独立 Critic 实际拒绝 4 条不合格提案
- 诊断分布（78 条）：`UNRESOLVED_NO_PARTNO` 63、`KICAD_UNKNOWN_MOUNT` 7、`CRITIC_REJECTED_CHANGE` 4、`NO_POWER_NETWORK_GEOMETRY` 2、`KICAD_BAD_NUMBER` 2
- `reports/pic_programmer_wishful.json`：`n_critical=1`、`n_warning=3`；SIM-01 证据为 `实测网络 /pic_sockets/VCC_PIC 线宽 0.35mm`（`assumed=False`）

### 两条 CLI 实跑输出

- `--auto-supply`（凭证隔离）：`exit=0`；`查料状态: 降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）`；`RI: 38.0 -> 63.0（需补全/替代）`；诊断 19 条。
- `--multiagent`（凭证隔离）：`exit=0`；`RI: 33.0 -> 33.0`；`dag_layers=5`、`trace=11`、`critic_independent=True`、诊断 0 条。

---

## ④ 证据文件路径（工程内相对路径）

| 结论 | 证据文件 |
|---|---|
| 214/214 全量测试 | `tests/run_all.py`、`tests/test_v12.py` |
| 71 项新增回归明细 | `tests/test_v12.py` |
| 10/10 变异 | `tests/mutation_test.py` |
| 7 处口径变更 | `CHANGELOG.md` §4、`tests/run_tests.py`、`tests/test_process_capability.py`、`tests/test_multiagent.py`、`tests/test_lcsc_contract.py`、`tests/test_v11.py` |
| 离线基线样本（v1.2） | `reports/pic_programmer_report.json`、`reports/pic_programmer_wishful.json` |
| 归档旧样本（v1.1） | `reports/archive/pic_programmer_report_v1.1.json`、`reports/archive/pic_programmer_wishful_v1.1.json` |
| 边界说明 | `docs/known_boundaries.md` 边界 7、`CHANGELOG.md` |
| 工艺能力快照脚本 | `scripts/fetch_capabilities.py` |
| 桌面真 API 报告与落盘文档 | `D:\ChipRevive\data\reports\20261229_185523_pic_programmer.json` / `.md`、`D:\ChipRevive\data\reports\20261229_185456_pic_programmer_docs\`（4 文件） |
| 桌面安装版 | `D:\ChipRevive\ChipRevive.exe`、`app/backend.py`、`app/gui.py`、`core/` |

---

## ⑤ 新发现问题与边界

1. **D6 无料号工程 S 诚实归零（修 bug 而非退步）**：v1.1 以 `comp.value` 模糊查料得到的 `pic` 62/63 映射与 S 分属虚高，自 v1.2 起失效；已记 `docs/known_boundaries.md` 边界 7。需真实 S 分时须补全器件立创编号或显式按 `ref` 注入已核对映射。
2. **`--multiagent` 离线路径仍 33.0→33.0**：专家提案默认 `dry_run=True` 属安全默认，离线路径无真实写操作；D12 使收敛原因与 trace 可解释，但多 Agent 真实提分需把 D4 几何提案接入专家层（见 003 建议）。
3. **工艺能力快照未联网生成**：`scripts/fetch_capabilities.py` 已提供且带 `sha256` 校验，为保持离线确定性未自动联网执行；当前运行时使用内置 3 档 profile。
4. **飞书共享箱仍未授权**：组织数据安全 scope 限制未解除，不影响本单交付；回传仍以本地回令 + `@` 附件为准。

---

## ⑥ 下一步建议（003 单）

| 优先级 | 建议 | 需要支持 |
|---|---|---|
| 高 | 将 D4 结构化几何提案接入专家层，使 `--multiagent` 与专家评审产生真实 M/S 提分 | 指挥端确认专家提案可写 IR 的边界 |
| 高 | 为 `pic_programmer` 样例补真实立创编号，端到端展示 S 维满级（35 分权重真实反映现货率） | 指挥端提供或确认样例器件料号 |
| 中 | 评估是否启用 `scripts/fetch_capabilities.py` 生成的板厂能力快照作为运行时只读基线 | 指挥端确认快照来源与更新频率 |
| 中 | 解除飞书自建应用数据安全 scope 限制，打通共享箱自动上传 | 飞书组织管理员审批 |
| 低 | 扩展 D30 至 IPC-2152 多层板/2oz 完整查表矩阵与差分阻抗叠层联动 | 无 |
