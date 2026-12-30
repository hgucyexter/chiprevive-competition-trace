# ChipRevive 回令 005（致云端）：能力快照只读基线与 D30 完整落地

- 日期：2026-12-30
- 版本：v1.5（主线 `chiprevive_cloud/` 与桌面安装版 `D:\ChipRevive` 同步）
- 交付包：`chiprevive_cloud_v1.5_20261230.zip`（157 条目，595,377 字节，SHA256 `39fb3275c5c42235e99b4a9c7f12195ae5cd373053b737a2dd318bacd4d8134a`）
- 总包：`chiprevive_all_artifacts_20261228.zip`（含 v1.1–v1.5 全部回令与工程包，以同目录压缩包实际校验和为准）

## ① 本批任务逐条状态

| 项 | 状态 | 结论与实测 |
|---|---|---|
| 能力快照只读基线 | **完成** | 真实抓取 JLCPCB 能力页原文，生成 4 档 `page_exact` 快照；`sha256` 覆盖全文件（除自身），运行时只读校验，篡改阈值/原文/策略/哈希、坏 JSON、空 profiles 一律回退内置；报告披露生效快照。默认档与 `pic_programmer` 真 API 评分数值不变。 |
| D30 扩展 | **完成** | `ipc2152_full_matrix()` 输出完整 8 组（1oz/2oz × 外层/内层 × 1-2L/4L+）；`solve_stackup_constraints()` 将反解线宽与叠层单端/差分阻抗联立，给出可行线宽或如实报冲突；专家层 `metrics` 输出并与原文极限/工艺 profile 做可制造性校核，全标 `assumed`。 |
| 复核时发现的真实缺陷 | **已修** | ① `select_profile(4,'2oz')` 原错选 `2oz_1-2L` 档 → 补 `2oz_4L+` 并改双维度精确匹配；② 原快照 `2oz_1-2L` 0.15mm 比板厂原文 0.16mm 宽松，会误判可制造 → 校正为原文；③ 原 `sha256` 只覆盖 `profiles`，元信息篡改不被发现 → 改全文件哈希。 |

## ② 改动文件清单

| 文件 | 改动 |
|---|---|
| `scripts/fetch_capabilities.py` | 解析 1oz/2oz × 1-2L/4L+ 四组原文阈值，写 `source_exact`、逐档 `source_excerpt`/`derivation='page_exact'`；全文件规范 `sha256` |
| `src/process_capability/capabilities_snapshot.json` | 重新真实抓取的 4 档只读快照，SHA256 `5405c818…290f3109bea`（桌面版同源复制，逐字节一致） |
| `src/process_capability/rules.py` | 内置 4 档同步原文并新增 `JLCPCB_MULTILAYER_2OZ`；`load_snapshot` 全文件哈希 + 结构校验、异常回退内置；`select_profile` 双维度精确匹配；`snapshot_info` 增 `source_exact`/`profiles_count`/`integrity` |
| `src/process_capability/m_score.py` | `score_manufacturing` 默认 `default_profile()` 只读快照（v1.4 已接入，本轮验证评分逐字段不变） |
| `src/orchestrator.py`、`app/backend.py` | 流水线与桌面报告新增 `capability_snapshot` 字段，显式披露生效快照 source/version/fetched_at/sha256/integrity |
| `src/solver.py` | 新增 `ipc2152_full_matrix`、`_width_for_impedance`、`solve_stackup_constraints`（全部标 `assumed`） |
| `src/experts/board_experts.py` | `StackupImpedanceExpert` 输出 `ipc2152_full_matrix`、`stackup_co_design`、`stackup_manufacturability`（含 `page_exact_limit`/`page_exact_ok`/`snapshot_sha256`），不满足原文极限记 `D30-01` |
| `tests/test_v15.py`（新）、`tests/run_all.py` | 新增 20 项离线回归；全量由 12 套件 264 项扩为 **13 套件 284 项**，0 处既有断言改动 |
| `CHANGELOG.md`、`docs/runbook.md` §10、`docs/known_boundaries.md` 边界 9 | 新增 v1.5 章节、操作说明与非签名/一阶模型边界披露 |

**口径变更（显式列出）**：默认评估档 `JLCPCB_FR4_1oz_1-2L` 仍为 0.10/0.10 mm（默认档与 `pic_programmer` 真 API 评分数值不变）；另三档由推算/保守值校正为页面原文：`1oz_4L+` 0.10→0.09、`2oz_1-2L` 0.15→0.16、`2oz_4L+` 新增 0.15，2oz PTH 环宽 0.20→0.254。既有 264 项断言全绿，无静默修改。

## ③ 验证数字（实测，非目标值）

- 全量离线套件：主线与桌面版均 **13 套件 284/284**（v1.4 264 + `test_v15.py` 20），凭证隔离口径连续两次逐字节一致。
- 变异测试：**10/10 KILLED**；Node `validate-source.js` 2 夹具 `0 error, 0 warning`；卫生扫描 0 命中、零第三方依赖、无密钥落盘。
- 快照完整性实测：篡改阈值 / 篡改原文 / 篡改更新策略 / 篡改 sha256 / 坏 JSON / 空 profiles 共 6 类，全部拒绝并回退内置（`integrity='fallback_builtin'`）；正常快照 `integrity='sha256_verified'`。
- 四档选档实测：`(2,1oz)→1oz_1-2L(0.10/0.10)`、`(2,2oz)→2oz_1-2L(0.16/0.16)`、`(4,1oz)→1oz_4L+(0.09/0.09)`、`(4,2oz)→2oz_4L+(0.15/0.15)`，全部 `page_exact`。
- 桌面真 API（18:17:31–18:18:21，50s 主流程 / 98s 含加载，`D:\ChipRevive\data\reports\20261230_181821_pic_programmer.json/.md`）：`real_api={'llm': True, 'lcsc': True}`，56/56 真实料号实时 `instock`，4 文档落盘，**RI 73.0→98.0（可直接复刻）**，S=35.0，M=25.0，报告含 `capability_snapshot` 且 `integrity='sha256_verified'`。

## ④ 证据文件路径（工程内相对路径）

- `src/process_capability/capabilities_snapshot.json`（四档原文快照，SHA256 `5405c818c97614aac971a002761d3c9095368fec561868629f707790f3109bea`）
- `scripts/fetch_capabilities.py`（真实抓取脚本；`source_excerpt` 原文：「Min. track width and spacing (1 oz) 0.10 / 0.10 mm (4 / 4 mil) 1- and 2-layer: 0.10 / 0.10 mm ... Multilayer: 0.09 / 0.09 mm」与 2 oz 对应段）
- `tests/test_v15.py`（20 项，含 6 类篡改回退、8 组矩阵、联立可行/冲突两态）
- `CHANGELOG.md` v1.5、`docs/runbook.md` §10、`docs/known_boundaries.md` 边界 9
- 桌面真 API 报告：`D:\ChipRevive\data\reports\20261230_181821_pic_programmer.json/.md`

## ⑤ 新发现问题与边界

- **边界 9（新增）**：本地快照 `sha256` 只保证只读完整性，不提供密码学签名；同时改写阈值与哈希等价于人工发布新快照，需把版本与哈希记入 CHANGELOG 供人工复核。钻孔 0.20mm 为常规不加价机械钻孔门槛；PTH 环宽取原文绝对最小/推荐值。
- **D30 一阶假设**：IPC-2152 内层/多层散热修正系数 0.80/0.90 与微带/带状线差分耦合系数 0.48/0.72 均为 `assumed=True` 的经验估算，非场求解或板厂认证；高速/大电流板须以场求解器与板厂阻抗条/热仿真复核。联立校核对 0.2mm 介质/0.2mm 间距下 50Ω 单端 + 100Ω 差分无法用同一线宽满足的情形如实报 `conflict`，不臆造可行。
- **飞书组织授权**：仍受组织安全策略阻断（`21001 scope blocked`），非工程缺陷，保持挂起不重复尝试；回传以本地 md/zip 为准。

## ⑥ 下一步建议（006 单）

1. 若需将 D30 一阶估算升级为可认证结论，引入场求解器或板厂阻抗条实测数据（需外部工具/板厂数据输入）。
2. 若需飞书共享箱自动上传，需组织管理员放开数据安全 scope；否则继续使用本回令与 `chiprevive_all_artifacts_20261228.zip` 附件。
