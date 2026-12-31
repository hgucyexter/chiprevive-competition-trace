# ChipRevive 赛事留痕时间线

> 归档口径：工程 v1.6（2026-12-30），归档日 2026-12-31。所有时间为本机本地时间（UTC+8）。
> 本文件只记**实际发生并留有证据**的事项；未完成的外部事项单独列出，不计作工程成果。

---

## 2026-12-28 · 云端基线复验与真实 API 接线（v1.0 → v1.1 / 指挥单 001）

| 时间线 | 事项 | 结果 / 证据 |
|---|---|---|
| 12-28 | 复验云端工程包 v1.0（7 套件 119/119，变异 10/10，Node 校验器 2 夹具） | 作为本机复验起点；基线包 454,101 B，SHA256 `9ab78dac…` |
| 12-28 | 接入真实 DeepSeek（OpenAI 兼容）与立创商城 MCP（OAuth 2.0 + PKCE S256，scope `mcp:invoke`，Bearer `https://agent.szlcsc.com/mcp`） | `src/lcsc.py` 三处线上契约补丁：工具校准误命中 `search_channel_products`、`find_alternatives` 必填 `product_code`、`productRecordList[].productVO` 与 GBK/latin1 中文库存状态解码 |
| 12-28 | 安装 lceda-pro 到 `C:\Program Files\lceda-pro` 并接通 runner；PCB 画布回写失败如实记边界（边界 4） | 可用的真实回写通道为原理图 Source API |
| 12-28 | `run_pipeline` 新增 `diagnostics`、CLI `--auto-supply` 自动查料与无凭证诚实降级 | 9 套件 143/143，变异 10/10；v1.1 包（SHA256 `a26b90fc…`）与回令 `docs/return_reports/001_return_report.md` |
| 12-28 | 飞书共享箱（指挥单 001 可选项） | 组织数据安全策略阻断（`21001 scope blocked`），**上传 0 文件**；后续判定对交付无实质意义、保持挂起（见 `docs/wiring/FEISHU_CLARIFICATION_20261230.md`） |

## 2026-12-29 · 满级回升与桌面真应用（v1.2 / 指挥单 002）

| 时间线 | 事项 | 结果 / 证据 |
|---|---|---|
| 12-29 | 按指挥单 002 D1–D31 满级回升：供应链统一访问器 `supply_by_ref`、禁止器件值当料号、Critic 独立角色 + 结构化 JSON 裁决、HITL、文档真落盘 + 事实自检 `DOC_FACT_MISMATCH`、M 维固定分母 25 + `coverage`、实测间距、`GovernedMCPClient` 重试/退避/SSE、`RealCLIWriter` 写后复核 | 10 套件 214/214，变异 10/10；口径变更 7 处全部显式列于 `docs/CHANGELOG.md` v1.2 §4 |
| 12-29 | 桌面真应用落地 `D:\ChipRevive`：原生 C 启动器（`ChipRevive.exe`）+ Python 3.12 tkinter GUI + `app/backend.py` + `core/`，真实调用 DeepSeek 与立创 MCP，不画假界面 | 桌面真 API 端到端：`pic_programmer` RI 38.0→63.0，4 文档落盘，`critic_independent=True`；v1.2 包（SHA256 `8f3b4229…`）与回令 `002_return_report.md` |

## 2026-12-30 上午 · 专家层几何提案与真实料号 sidecar（v1.3 / 指挥单 003）

| 时间线 | 事项 | 结果 / 证据 |
|---|---|---|
| 12-30 | 高 1：专家层产出可执行结构化几何提案（`solver` 实算线宽 → 独立 Critic → `geometry_validator` → HITL，默认 `AutoDeny`，显式 `--approve-geometry` 仅改内存 IR），M 维真实重算提分 | 判定用例 33.0→40.0；11 套件 239/239 |
| 12-30 | 高 2：用真实立创 MCP 严格核对 38/63 条料号 sidecar；并修线上 `search_components` 第 4 处契约差异（`result.searchResult.items[].productVO`） | `data/samples/pic_programmer.lcsc_map.json`；桌面真 API 17:39–17:40（86s）：38 条实时 `instock`、25 条诚实 `UNRESOLVED_NO_PARTNO`、RI 59.1→84.1（S=21.1 不虚增）；v1.3 包（SHA256 `d5fa5be1…`）与回令 `003_return_report.md` |

## 2026-12-30 下午 · S 维满级收口、审批单、能力快照、D30（v1.4 / 004；v1.5 / 005）

| 时间线 | 事项 | 结果 / 证据 |
|---|---|---|
| 12-30 | v1.4：S 维排除 7 个非采购件（安装孔/焊盘跳线）；J1 `C77831` 真核对 → sidecar 39/63；建立 `<stem>.lcsc_approval.json` 显式审批契约（必须 `approved_by + reason + 真实现货`）；启用 JLCPCB 能力快照只读基线；D30 IPC-2152 矩阵与叠层联动 | 12 套件 264/264；口径变更 3 处显式列入 CHANGELOG |
| 12-30 | 指挥端 A/B/C/D 四组显式批准 17 条料号（每条经真 MCP 核对现货并带 `approved_by + reason`） | **56/56 BOM 采购件全现货、S=35.0**；未批准态可复现 39/56 → S=24.4（`tests/test_v14.py` V14-25 覆盖两态） |
| 12-30 | v1.4/v1.5 桌面真 API 端到端（未批准 18:01；已批准 18:07 与 18:18） | 未批准：`initial` 62.4（D0/S24.4/M25/C13）→ `final` 87.4；已批准：`initial` 73.0 → `final` 98.0；证据 `evidence/approval_off/`、`evidence/real_api/` 及 `docs/00_PROJECT_STATUS.md` §5.2.1 |
| 12-30 | v1.5：复核 v1.4 发现并修 3 处真实缺陷——① `select_profile(4,'2oz')` 错选 1-2L 档 → 补 `2oz_4L+` 并改层数+铜厚双维度精确匹配；② `2oz_1-2L` 0.15mm 宽于板厂原文 0.16mm 会误判可制造 → 按原文校正；③ 快照 sha256 只覆盖 profiles → 改为覆盖除自身外全部内容 | 四档全部 `page_exact`：`1oz_1-2L 0.10/0.10`、`1oz_4L+ 0.09/0.09`、`2oz_1-2L 0.16/0.16`、`2oz_4L+ 0.15/0.15`；D30 补完整 8 组矩阵与载流/阻抗联立校核；13 套件 284/284；v1.4 包（SHA256 `c745e3db…`）、v1.5 包（SHA256 `39fb3275…`）、回令 004/005 |

## 2026-12-30 晚 · 评委复核整改（v1.6 / 006）

| 时间线 | 事项 | 结果 / 证据 |
|---|---|---|
| 12-30 | 评委指出两处披露口径问题：① RI 73.0 与「未批准 24.4」算术对不上（须复算逐维明细）；② D=25、M=25 满分缺依据、C=13/15 缺扣 2 分说明 | 复算确认：73.0 是已批准态 `initial`（D=0），非未批准态；新增 `docs/00_PROJECT_STATUS.md` §5.2.1 四行逐维对账表（62.4 / 87.4 / 73.0 / 98.0 全部与原始 JSON `initial`/`final` 逐项相等） |
| 12-30 | 查实 D 维 `fab_files` 5 分原仅内存布尔置位、无实体文件，属占位满分风险 | 新增确定性 `_fab_doc(ir)` 生成 `FAB.md`（制板参数 + 四类实测几何 + 诚实边界），`persist()` 落盘 5 文件；`fab_files` 置位绑定真实正文与事实自检；无正文 D=20.0（回归 V16-4 覆盖）；显式口径变更 1 处（D2-3：4→5 文件）列入 CHANGELOG |
| 12-30 | 新增 `tests/test_v16.py` 6 项；主线与桌面各跑一遍全量护栏 | **14 套件 290/290**、两遍逐字节一致；变异 10/10 KILLED；Node 2 夹具 0 error/0 warning；卫生扫描 0 命中 |
| 12-30 19:54:30–19:55:09 | 桌面真 API 端到端重跑 | `real_api={'llm': True, 'lcsc': True}`；**56/56 实时 `instock`**；**5 文档落盘**；**RI 73.0→98.0**；证据 `evidence/real_api/20261230_195509_pic_programmer.json/.md` 与 `evidence/real_api/docs_20261230_195449/`；v1.6 包（158 条目、600,120 B、SHA256 `4b64fb6b…`）与回令 `006_return_report.md` |

## 2026-12-31 · GitHub 赛事留痕归档

| 事项 | 内容 |
|---|---|
| 建立仓库 | 本地归档目录 `chiprevive-competition-trace/`：`cloud/`（v1.6 源码）+ `desktop/`（桌面真应用源码）+ `docs/`（总览/CHANGELOG/回令/断点单/接线报告）+ `evidence/`（真 API 报告、5 文档快照、未批准对照、料号核对记录、`SHA256SUMS.txt`）+ `dist/`（v1.1–v1.6 六个不可变工程包） |
| 留痕原则 | 只收录可复算的实测结果；所有原始文件保真（`cloud/` 仅 1 处本机绝对路径脱敏为相对路径，原地归档以 `dist/v1.6` zip 为准）；不含任何密钥、token、OAuth 缓存 |

---

## 版本护栏演进一览（实测）

| 版本 | 套件 / 用例 | 变异测试 | Node 夹具 | 真 API RI（`pic_programmer`） |
|---|---|---|---|---|
| v1.0 | 7 套件 119/119 | 10/10 KILLED | 0 error | —（基线，未接真 API） |
| v1.1 | 9 套件 143/143 | 10/10 KILLED | 0 error | 55.2→78.2（模糊查料口径，v1.2 起作废） |
| v1.2 | 10 套件 214/214 | 10/10 KILLED | 0 error | 38.0→63.0（D 维补至 25，4 文档） |
| v1.3 | 11 套件 239/239 | 10/10 KILLED | 0 error | 59.1→84.1（S=21.1，38/63，不虚增） |
| v1.4 | 12 套件 264/264 | 10/10 KILLED | 0 error | 未批准 62.4→87.4；已批准 73.0→98.0（S=35.0） |
| v1.5 | 13 套件 284/284 | 10/10 KILLED | 0 error | 同 v1.4 口径（快照三缺陷修复后数值不变） |
| v1.6 | **14 套件 290/290** | **10/10 KILLED** | **0 error / 0 warning** | **73.0→98.0（56/56，5 文档含 FAB.md）**；严格 Gerber 口径 93.0 |

## 已知未完成 / 外部挂起（如实列出，不计作工程成果）

1. **飞书共享箱自动上传**：组织安全策略阻断（`21001`），上传 0 文件；对当前交付无实质意义，已挂起，不重试。
2. **D30 一阶模型升级为板厂认证结论**：需场求解器或板厂阻抗条/热仿真数据；当前全部经验系数标 `assumed=True`。
3. **PCB 画布回写**：lceda-pro V4.1.140 保存产物与行式 codec 不兼容；目前可用的真实回写通道为原理图 Source API。
4. **Gerber/Excellon 实体**：`FAB.md` 只提供制板参数与几何检验清单，不含光绘/钻孔实体；严格口径下 D=20.0、RI=93.0。
