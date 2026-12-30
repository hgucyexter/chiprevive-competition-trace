# ChipRevive 指挥单 004 回令（未完成任务收口 · 致指挥端）

- 回令编号：004
- 日期：2026-12-30
- 执行方：workbuddy（本机 Windows 执行端；桌面安装版 `D:\ChipRevive` 与活代码主线 `chiprevive_cloud/` 同步至 v1.4）
- 对应单据：`CHIPREVIVE_CHECKPOINT_20261230.md` §4「未完成项（004 单起点）」
- 结论：**全部可落地任务闭环**——004 三项自主任务完成，指挥端四组型号/封装变更已显式批准并经真 MCP 现货复核，S 维达到满级 **35.0（56/56 BOM 采购件全现货）**；飞书自动上传受组织安全策略阻断，继续保持挂起，回传以本地 md/zip 为准。护栏实测 12 套件 **264/264**、变异 **10/10 KILLED**、Node 2 夹具 `0 error/0 warning`；桌面真 API（DeepSeek + 立创 MCP）**56/56 真实料号逐件实时 `instock`**，RI **73.0→98.0（可直接复刻）**，4 文档落盘。

---

## ① 本批任务逐条状态

| 编号 | 来源 | 状态 | 实测摘要 |
|---|---|---|---|
| 004-1 S 维口径修正与精确料号补全 | 003 §4 高 | 完成（自主部分） | 安装孔/焊盘跳线/基准点/丝印共 7 个 PCB 结构件从 S 维分母排除并透明披露；真 MCP 严格匹配补入 J1 `DB9-FEMAL` → `C77831`（蓝色 D-Sub 母 9P 插件，充足 5646），sidecar **39/63**；S 维由 21.1 修正为真实比例 **24.4 = 35×39/56**。新增 `<stem>.lcsc_approval.json` 显式审批契约与 8 组真 MCP 现货候选清单，**默认不批准任何型号/封装变更** |
| 004-2 板厂能力快照只读基线 | 003 §4 中 | 完成 | 修复输出路径后真实抓取 JLCPCB 能力页（HTTP 200，原文「Min. track width and spacing (1 oz) 0.10 / 0.10 mm」），生成带 `source/version/fetched_at/sha256/source_excerpt/update_policy/derivation` 的快照；运行时 `default_profile()` 只读加载并校验 sha256，篡改即回退内置；阈值与内置逐项一致，评分数值不变，来源升级为可追溯 `2026-12-30` |
| 004-3 D30 扩展 | 003 §4 低 | 完成 | `solver` 新增 IPC-2152 1oz/2oz × 外层/内层 × 1-2L/4L+ 载流矩阵、反解线宽与叠层联动单端/差分阻抗（2 层微带、4+ 层带状线，全部标 `assumed`）；`LayoutExpert`/`StackupImpedanceExpert` 接入 `metrics` 并对照工艺 profile 做可制造性校核 |
| 004-4 S 维满级 35.0 | 003 §4 高 | 完成（指挥端四组批准） | 指挥端明确批准 A/B/C/D 四组；`scripts/apply_partno_approval.py` 生成 17 条带 `approved_by + reason` 的显式审批单，2 条 `--override` 料号经真 MCP 按编号核对现货；sidecar 39 + 审批 17 = **56/56 BOM 采购件**，S=**35.0**，桌面真 API 56/56 实时 `instock`，RI **73.0→98.0** |
| 飞书共享箱自动上传 | 003 §4 中 | 挂起（外部阻断） | 组织安全策略阻断 `user_code` 登录与数据安全 scope（`21001 scope blocked`），无法由本机自主放开；按断点要求**未重复尝试授权**。云端可读交付以本地 `md`/`zip` 附件为准 |

## ② 改动文件清单

| 文件 | 改动 |
|---|---|
| `src/scoring.py` | 新增 `NON_PROCUREMENT_FOOTPRINTS` / `is_procurement_component` / `procurement_components`；`supply_stats` / `score_supply` 只统计 BOM 采购件并披露排除数 |
| `src/partno.py` | 新增 `approval_path` / `load_partno_approval` / `load_verified_partno_map`；审批单字段与现货校验，缺字段拒绝并记 `PARTNO_APPROVAL_REJECTED` |
| `src/orchestrator.py`、`app/backend.py` | 改为合并加载 sidecar + 显式审批单（审批优先） |
| `scripts/build_pic_partno_map.py` | 补 J1 `DB9 母 9P 插件` 严格匹配（39/63），同步证据文件 |
| `scripts/build_partno_review.py`（新） | 真 MCP 生成 8 组 candidates + 2 组 `needs_input` 的审批清单 JSON/MD |
| `scripts/apply_partno_approval.py`（新） | 按 `--groups` + 必填 `--approved-by` 生成审批单；`--override` 料号经真 MCP 现货核对；`--clear` 撤销 |
| `scripts/fetch_capabilities.py` | 修复 `src/` 输出路径并兼容桌面 `core/`；增加 `derivation`、`source_excerpt`、`update_policy`、`--out` |
| `src/process_capability/capabilities_snapshot.json`（新） | 真实抓取的只读能力快照（SHA256 `bb34d46a…462e`） |
| `src/process_capability/rules.py`、`m_score.py` | 新增 `default_profile()` / `snapshot_info()`；默认 M 评分走只读快照 |
| `src/solver.py` | 新增 `ipc2152_matrix_factor` / `ipc2152_capacity_matrix` / `required_width_ipc2152` / `stackup_impedance` |
| `src/experts/board_experts.py` | `LayoutExpert` 与 `StackupImpedanceExpert` 输出 IPC-2152 矩阵、叠层阻抗与可制造性校核 `metrics` |
| `data/samples/pic_programmer.lcsc_approval.json`（新） | 指挥端四组显式批准 17 条，每条含 `approved_by + reason + 真 MCP 现货字段`；桌面版同步至 `samples/`、`data/samples/` |
| `tests/test_v14.py`（新）、`tests/run_all.py` | 新增 25 项离线回归（含 V14-25 两态可复现）；全量 12 套件 264 项 |
| `tests/test_v13.py`、`tests/test_process_capability.py` | 仅 3 处口径变更断言（见下），无静默修改 |
| `CHANGELOG.md`、`docs/known_boundaries.md`、`docs/runbook.md` | 新增 v1.4 章节（含 §5 指挥端批准）、边界 8 更新、runbook §9 |
| `data/samples/pic_programmer.lcsc_map.json`、`reports/pic_programmer_partno_evidence.json`、`reports/pic_programmer_partno_review.json`、`docs/pic_programmer_partno_review.md` | 39 条精确映射、证据与审批候选清单；桌面版同步至 `samples/`、`data/reports/`、`docs/` |

**口径变更（显式列出）**：① `test_v13.py` V13-16 sidecar 38→39 条；② `test_v13.py` V13-20 由 S=21.1（38/63）改为公式化 `35×现货数/56`（未批准 24.4，全部批准 35.0）；③ `test_process_capability.py` P2 由 `DEFAULT_PROFILE in available_profiles()` 对象全等改为同名 profile 阈值逐项一致（快照版本 `2026-12-30` 与内置 `2026-12-28` 元信息不同、阈值相同）。

## ③ 验证数字（实测，非目标值）

- 全量离线套件：**12 套件 264/264**（v1.3 239 + `test_v14.py` 25），凭证隔离口径下连续两次逐字节一致；主线与桌面版均全绿。
- 变异测试：**10/10 KILLED**；Node `validate-source.js` 2 夹具 `0 error, 0 warning`；卫生扫描 0 命中、零第三方依赖、无密钥落盘。
- 桌面真 API（18:05:45–18:07:17，98s，`D:\ChipRevive\data\reports\20261230_180717_pic_programmer.json/.md`）：`real_api={'llm': True, 'lcsc': True}`，**56/56 真实料号逐件实时 `instock`**（39 条 sidecar + 17 条显式审批），`UNRESOLVED_NO_PARTNO` 0 条，4 个真文档落盘，RI **73.0→98.0（可直接复刻）**，S=**35.0（满级）**（现货 56 | BOM 采购件 56 | 排除非采购件 7）。
- 能力快照原文：`Min. track width and spacing (1 oz) 0.10 / 0.10 mm`；`source_excerpt` 与 `sha256` 已入快照，篡改校验测试通过。
- D30 矩阵自检：2oz 外层载流 > 1oz 外层；4+ 层内层 < 2 层内层；2 层 `microstrip` / 4 层 `stripline` 且 `assumed=True`。

## ④ 证据文件路径（工程内相对路径）

- `data/samples/pic_programmer.lcsc_map.json`（39 条真 MCP 精确核对）
- `data/samples/pic_programmer.lcsc_approval.json`（指挥端四组显式批准 17 条）
- `reports/pic_programmer_partno_evidence.json`（63 条逐件证据）
- `reports/pic_programmer_partno_review.json`、`docs/pic_programmer_partno_review.md`（8 组真 MCP 候选 + 2 组待确认）
- `src/process_capability/capabilities_snapshot.json`（真实抓取只读快照）
- `CHANGELOG.md` §v1.4、`docs/known_boundaries.md` 边界 8、`docs/runbook.md` §9
- `tests/test_v14.py`（25 项 004 回归，含两态可复现）
- 桌面真 API 报告：`D:\ChipRevive\data\reports\20261230_180717_pic_programmer.json/.md`

## ⑤ 新发现问题与边界

- **边界 8 更新**：63 个条目中 7 个是 PCB 工艺结构件（安装孔/焊盘跳线）而非 BOM 采购件，原按器件计数会虚增 S 分母；v1.4 已排除并披露。其余 17 个采购件在指挥端显式批准封装变更/等效替代/具体型号后，已通过真 MCP 现货核对写入审批单，S 达满级 35.0；**审批单可随时 `--clear` 撤销并回退到 39/56=24.4 的诚实口径**。
- **能力快照来源说明**：`2oz` 档的线宽/间距 `0.15/0.15mm` 与 `1oz × 1.5` 推算值一致，快照已用 `derivation='derived_from_1oz_x1.5'` 显式标注，不冒充板厂页面原文。
- **飞书组织授权**：非工程缺陷；需组织管理员放开数据安全 scope 并发布应用，本机侧不重复尝试。

## ⑥ 下一步建议（005 单）

- 004 单全部工程任务已闭环，无待指挥端确认的 S 维问题；`pic_programmer` 样例 56/56 BOM 采购件真现货、RI 98.0。
- 唯一外部挂起项：飞书共享箱自动上传需组织管理员放开数据安全 scope；如只需「你和云端都能读的文档」，直接使用本回令与 `chiprevive_all_artifacts_20261228.zip` 附件即可，无需发布飞书应用。
- 可选增强（无外部依赖）：把 D30 IPC-2152 矩阵与差分阻抗叠层联动接入真实 produce 报告章节，或在其他自有工程上复用本审批单机制。
