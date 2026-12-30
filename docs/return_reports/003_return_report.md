# ChipRevive 指挥单 003 回令（高优先两项 · 致指挥端）

- 回令编号：003
- 日期：2026-12-30
- 执行方：workbuddy（本机 Windows 执行端；桌面安装版 `D:\ChipRevive` 与活代码主线 `chiprevive_cloud/` 同步）
- 对应单据：指挥单 002 §6「下一步建议（003 单）」两项高优先
- 结论：**两项高优先全部完成**；另修复线上立创 MCP 商品列表字段第 4 处契约差异。全量护栏 239/239、变异 10/10 KILLED、Node 2 夹具 `ok=true`；桌面真 API 实测 DeepSeek + 立创 MCP 全部 38 条已核对料号实时 `instock`，RI 59.1→84.1。中/低优先项未启动，留待指挥端确认。

---

## ① 本批任务逐条状态

| 编号 | 来源 | 状态 | 实测摘要 |
|---|---|---|---|
| 003-高1 | 002 §6 高 | 完成 | D4 结构化几何提案接入 `LayoutExpert` 与 `MultiAgentOrchestrator`；经独立 Critic + 确定性越界校验 + HITL 批准后真实写内存 BoardIR 并同步 M 维线宽样本；默认 `AutoDeny` 不变。离线判定用例实测 RI **33.0→40.0（+7.0）**，trace 记 `IR_GEOMETRY_APPLIED`，多轮幂等不重复提交 |
| 003-高2 | 002 §6 高 | 完成（严格口径） | 真立创 MCP 逐组查料并核对「型号/参数 + THT 封装 + 现货」，**38/63** 条通过并写入 sidecar；25 条含糊型号/封装无现货如实留空，S 维按真实现货率 **21.1 = 35×38/63** 计分，不硬凑 35.0。桌面真 API 逐件实时查料 38/38 `instock` |
| 线上契约补丁 4 | 本批新发现 | 完成 | `src/lcsc.py::_products` 兼容线上真实 `result.searchResult.items[].productVO`（v1.1 只认 `productRecordList`），修复真料号 `check_part` 误判 `unknown`；真查 4 个料号全部 `instock` |
| 003-中1 / 中2 / 低1 | 002 §6 | 未启动 | 板厂能力快照运行时基线、飞书组织授权、D30 扩展均需指挥端输入或管理员审批，保持挂起 |

## ② 改动文件清单

### 代码（工程内相对路径；桌面版 `D:\ChipRevive\core\` 同步）

| 文件 | 一句话原因 |
|---|---|
| `src/geometry.py`（新增） | 共用 `apply_geometry_payload` / `geometry_validator` / `geometry_key`，validator 在 Critic 回退模型下仍强制结构/越界/网络存在校验 |
| `src/partno.py`（新增） | sidecar `load_partno_map` / `inject_partno` / `supply_from_verified_map`；只接受 C 开头真实料号与现货条目 |
| `src/experts/base.py` | `Proposal` 增 `payload` 字段 |
| `src/experts/board_experts.py` | `LayoutExpert` 对实测细电源线产出可执行几何提案；无低于阈值实测线宽时保持 dry_run 文字提案 |
| `src/multiagent/orchestrator.py` | 几何提案走载荷审查 + validator + HITL + 真写内存 IR + 真实前后 RI trace + 幂等去重 |
| `src/repair.py` | `_apply_geometry` / `_change_key` 复用 `geometry.py`；几何提案 Critic 传 validator |
| `src/orchestrator.py` | `--approve-geometry` 与 `run_multiagent_pipeline(..., hitl, approve_geometry)`；`run_pipeline` 支持 sidecar 注入；`run_auto_supply_pipeline` 先注入真实料号再查料 |
| `src/lcsc.py` | `_products` 兼容线上 `items` 字段（第 4 处契约补丁） |
| `app/backend.py` | 桌面后端解析后注入 sidecar 料号，报告增 `partno` 字段 |

### 脚本、样例与证据

| 文件 | 一句话原因 |
|---|---|
| `scripts/build_pic_partno_map.py`（新增） | 真 MCP 批量查料 + 严格核对，产出 sidecar 与全量证据 |
| `scripts/probe_pic_candidates.py`（新增） | 候选探查工具，落盘 38 组原始候选 |
| `data/samples/pic_programmer.lcsc_map.json`（新增） | 38 条经核对真实立创编号（含 product_code/型号/封装/库存/查询依据）；同步桌面 `samples/` 与 `data/samples/` |
| `reports/pic_programmer_partno_evidence.json`（新增） | 63 器件逐条证据与 25 条未核对原因；同步桌面 `data/reports/` |
| `reports/pic_programmer_candidates.json`（新增） | 38 组原始 MCP 候选留痕 |

### 测试与文档

| 文件 | 一句话原因 |
|---|---|
| `tests/test_v13.py`（新增） | 25 项新验收：几何提案与 validator、AutoDeny/批准写 IR、真实提分、幂等、不物化、sidecar 注入与现货率 |
| `tests/run_all.py` | 纳入 `test_v13.py`，10 套件 214 → 11 套件 239 |
| `CHANGELOG.md` | 新增 v1.3 章节，含实测证据与「0 处既有断言改动」 |
| `docs/known_boundaries.md` | 新增边界 8（25 个器件不可臆造原因） |
| `docs/runbook.md` | 新增 §8（`--approve-geometry`、sidecar 重建命令） |

### 口径变更

**本批 0 处既有测试断言改动**；未放宽任何安全默认或真实回写门控。

## ③ 验证数字

### 护栏（凭证隔离口径）

- Python 全量：**11 套件 239/239**（原有 214 + `test_v13.py` 25），连续两次逐字节一致。
- 变异测试：**10/10 KILLED**。
- Node `validate-source.js`：2 个 `.epcb2` 夹具均 `0 error, 0 warning, 0 info`。
- 卫生扫描：`__pycache__`/`.pyc`/`.tmp`/`_backup`/密钥模式 0 命中；新增文件仅用标准库与项目内模块，零第三方依赖。

### 离线确定性样本与判定用例

- `pic_programmer.kicad_pcb` 快照：RI **59.1→84.1**，S=**21.1**（现货 38 | 可替代 0 | 停产 0 | unknown 25）。
- `geometry` 判定用例：0.05mm 实测电源线 → IPC-2221 目标 0.781mm，批准后 M 18.0→25.0（RI +7.0）；默认 `AutoDeny` 记 `WRITE_DENIED_BY_HITL` 且 RI 不虚增。
- `--multiagent` 真实样例仍 `critic_independent=True` 且不臆造几何提分（无低于阈值实测电源线）。

### 桌面真 API 端到端（2026-12-30 17:39–17:40，86s）

- `real_api={'llm': True, 'lcsc': True}`；DeepSeek 真实接口生成 5 类文档正文、4 个真文档落盘。
- 立创 MCP 真实逐件查料：**38/38 实时 `instock`**；25 个无料号器件记 `UNRESOLVED_NO_PARTNO`，S=21.1 不虚增。
- RI **59.1→84.1（可直接复刻）**；独立 Critic 与文档事实自检保持启用。
- 报告：`D:\ChipRevive\data\reports\20261230_174057_pic_programmer.json/.md`。

## ④ 证据文件路径（工程内相对路径）

- `CHANGELOG.md` §v1.3、§4 实测证据
- `docs/known_boundaries.md` 边界 8、`docs/runbook.md` §8
- `tests/test_v13.py` V13-1…V13-21
- `data/samples/pic_programmer.lcsc_map.json`、`reports/pic_programmer_partno_evidence.json`、`reports/pic_programmer_candidates.json`
- 打包：`chiprevive_cloud_v1.3_20261230.zip`（149 条目，562,983 字节，SHA256 `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6`）

## ⑤ 新发现问题与边界

1. **边界 8：25 个器件不可臆造**：含糊占位型号（`PIC_8_PINS`、`PIC_18_PINS`、`24Cxx`、`SUPP28`、`CONN_1`/`CONN_2`、`JUMPER`、`SCHOTTKY`、`0`、`RV1=1K`）或精确 THT 封装无现货（`BAT43` DO-35 精确型号 C2969830 无货，不以 SOD-123/323 贴片冒充；`BC237`/`BC307` TO-92；`DB9` 母座直插）。要 S 维满级 35.0 须指挥端确认具体型号或可接受封装变更，不能由本端猜料。
2. **线上契约第 4 处差异**：`search_components` 实际返回 `result.searchResult.items[].productVO`，v1.1 补丁所认 `productRecordList` 已不在真实响应中；已改为双字段兼容，未改严格判定口径。
3. **专家写 IR 的边界**：本批把「几何提案写内存 IR」限定为显式批准（`--approve-geometry` 或注入 `AutoApproveHITL`）+ 独立 Critic + validator + HITL；不自动物化 `.eprj3`，真实回写仍需 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`。
4. **飞书共享箱仍挂起**：组织数据安全 scope 阻断未解除，回传仍以本地回令 + `@` 附件为准。

## ⑥ 下一步建议（004 单）

| 优先级 | 建议 | 需要支持 |
|---|---|---|
| 高 | 确认 `pic_programmer` 剩余 25 个器件的具体型号/可接受替代封装，补全 sidecar 后端到端展示 S=35.0 满级 | 指挥端提供器件型号或封装变更授权 |
| 中 | 启用 `scripts/fetch_capabilities.py` 生成板厂能力快照作运行时只读基线 | 确认快照来源与更新频率 |
| 中 | 解除飞书自建应用数据安全 scope 限制 | 飞书组织管理员审批 |
| 低 | D30 扩展 IPC-2152 多层板/2oz 矩阵与差分阻抗叠层联动 | 无 |
