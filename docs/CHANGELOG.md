# 变更日志（CHANGELOG）

本文件记录 ChipRevive 工程主线的版本边界与逐项改动。自指挥单 001 起，本机 `chiprevive_cloud/` 为活代码主线，云端基线 zip 仅为补丁前快照。

## v1.1（2026-12-28）

### 1. 真实立创 MCP 契约补丁（src/lcsc.py）

云端基线 v1.0 的 `src/lcsc.py` 按假设的 MCP 工具名与响应结构编写；接入本机真实 OAuth 直连（`https://agent.szlcsc.com/mcp`，`list_tools` 返回 14 个真实工具）后，实测发现三处不符，均已按真实契约修补：

| # | 改动文件 | 原因（与真实契约的不符点） | 处置 | 验证结果 |
|---|---|---|---|---|
| 1 | `src/lcsc.py` | 工具校准误命中：基线 `search_keywords=('search','product')` 的包含匹配在真实 `list_tools` 下会误命中 `search_channel_products` 而非商品查询工具 `search_components` | `LEGACY_SEARCH_ALIASES` 加入 `search_components`、`LEGACY_ALT_ALIASES` 加入 `find_alternatives`，精确别名优先于关键词匹配；保留 C6/C7「无 `names[0]` 兜底、未命中显式抛 `ToolNotFoundError`」 | `ToolCalibration(search_tool='search_components', alternative_tool='find_alternatives', n_tools=14)`；离线契约桩校准用例通过 |
| 2 | `src/lcsc.py` | 替代料入参不符：基线统一以 `{'keyword': ...}` 调用替代工具，真实 `find_alternatives` 的 schema 必填 `product_code`（C 开头商品编号）且 `additionalProperties=false` | `check_part` 按真实 schema 调用：`search_components` 传 `{'keyword': part_number, 'page_size': 5}`；仅在精确型号无货且拿到 C 开头编号时以 `{'product_code': code, 'limit': 5}` 调用 `find_alternatives`，经 `mcp_gov.validate_arguments` 校验 | 离线契约桩参数断言通过；真实直连 `BC237` 精确无货+替代=`alt`、无替代=`unknown`，不臆断 EOL |
| 3 | `src/lcsc.py` | 响应结构与编码不符：真实 MCP 返回体为 `content[0].text` 内嵌 `result.searchResult.productRecordList[].productVO.stockStatus` 结构，且服务端把 GBK 中文以 latin1 字节回传（如「充足」回传为 `³ä×ã`），基线的 `stock`/`inventory` 扁平字段假设读不到库存 | 新增 `_decode_status` / `_norm` / `_products` / `_classify`：还原 GBK/latin1 中文、解析 `productRecordList`、按严格口径判定（精确料号/型号+现货=`instock`；模糊命中+现货或精确型号有替代=`alt`；证据不足=`unknown`，符合 C8）；保留 `_status_from_product` 扁平结构兼容与 `Diagnostics` 非静默记录（C9） | 离线契约桩 14/14 PASS；真实直连 pic_programmer 62/63 器件映射（instock 1 / alt 50 / unknown 11 / eol 0，1 条 `LCSC_PART_QUERY_FAILED` 诊断），RI 55.2→78.2；demo_sensor 3/3 映射（alt 3），RI 61.0→84.0 |

补丁后质量护栏：全量 Python 测试 119/119、lcsc 契约桩 14/14、变异测试 10/10 KILLED、Node 校验 2 夹具 `ok=true`/`errors=0`、零第三方依赖、无密钥落盘。

### 2. 产品增强（任务 B）

| # | 改动文件 | 内容 | 验证结果 |
|---|---|---|---|
| 4 | `src/orchestrator.py` | 新增 `--auto-supply` 与 `run_auto_supply_pipeline(path, supply_client=None)`：单命令执行「解析 → `LCSCSupply().build_supply_map(ir)` → `run_pipeline(path, supply=...)`」；无凭证时 `build_supply_map` 返回空映射、报告 `diagnostics` 记 `LCSC_SUPPLY_UNAVAILABLE`、CLI 打印降级提示；`--auto-supply` 与 `--wishful` 互斥；`run_pipeline(supply=None)` 手动注入语义不变 | `tests/test_v11.py` V4–V8、V10 通过；CLI 降级路径实测 `exit=0`、S=0、RI 40.0 |
| 5 | `src/orchestrator.py` | `run_pipeline` 返回字典新增 `diagnostics` 字段，取自 `ir.diagnostics.to_list()`，并支持合并外部诊断；既有 5 个报告字段不删不改 | `tests/test_v11.py` V1–V3、V7、V9 通过；`reports/pic_programmer_report.json` 已同步更新，新增 2 条 `KICAD_BAD_NUMBER` 可见诊断，RI 仍 38.0→61.0 |
| 6 | `tests/test_lcsc_contract.py` | 将 v1.1 的 14 项 `src/lcsc.py` 真实 MCP 契约桩纳入工程内测试套件（原本机脚本为 `local_wiring/verify_patched_lcsc.py`） | 14/14 PASS，纳入 `tests/run_all.py` |
| 7 | `tests/test_v11.py` | 新增 10 项离线测试，用注入式桩隔离网络与真实 LLM，覆盖自动查料、降级、单器件失败诊断、报告 diagnostics 有/无事件、确定性、CLI 互斥 | 10/10 PASS |
| 8 | `tests/run_all.py` | 纳入上述两个新套件，总入口由 7 套件 119 项扩展为 9 套件 143 项 | 143/143 PASS |
| 9 | `reports/pic_programmer_report.json` | 按 B2 同步更新基线样本，新增 `diagnostics` 字段，既有字段逐项一致 | RI 38.0→61.0 不变；诊断 2 条 |

### 3. 边界与证据（任务 C）

| # | 改动文件 | 内容 | 验证结果 |
|---|---|---|---|
| 10 | `docs/known_boundaries.md` | 新建边界文档，收录 5 项边界（编辑器索引 JSON、真实 LLM 确定性、自动查料降级、PCB 画布回写状态、样例板 KiCad 诊断） | 每条含现象、触发条件、当前处理方式 |
| 11 | `reports/pcb_canvas_retry_log.json` | 新会话重试 PCB 画布回写的完整操作日志与结论 | 见边界 4；测试工程已复位为 3 器件/3 网络/6 焊盘、`format validate` error=0 |

### 4. v1.1 最终护栏数字（任务 D，2026-12-29 正式复验）

- 全量 Python 测试：**9 套件 143/143**（14+48+6+10+18+13+10+14+10），凭证隔离口径下连续两次输出逐字节一致
- 变异测试：**10/10 KILLED**
- Node `validate-source.js`：2 个 `.epcb2` 夹具均 `ok=true`、`error=0`、`warning=0`
- 零第三方依赖、无密钥落盘、工作树无 `__pycache__`/`.git`/`_backup`/临时文件
- 离线 FallbackLLM 模式逐字节一致；真实 LLM 输出单独标注
- 新增边界 6（`docs/known_boundaries.md`）：本机已注入真实 LLM/LCSC 凭证时直接跑离线套件会触达真实服务并导致 C14 桩冲突，须在子进程清除凭证后执行；同步更新 `docs/runbook.md` 验收清单为 9 套件 143 用例

## v1.8（2026-12-31，007：芯活内部许愿式硬件开发智能体）

- 新增 `src/wishful_repro.py`：`WishfulReproAgent` 把「愿望 + 源工程」经真实 LLM 规划 Agent 生成结构化规格，逐件真实立创 MCP 核验现货 + 嘉立创 EDA 系统库核验真实器件名/封装/引脚数，独立 Critic 结构化裁决，HITL 默认 AutoDeny，再调用 `scripts/repro_board.py` 真实建板。
- `scripts/repro_board.py` 新增 `auto_wire` 几何求解器：在真实 EDA 会话内用 `sch_SourcePin.getGeometry` 读系统库引脚绝对坐标，按源网表自动综合正交连线，不再依赖 LLM 手画折线；修复居中层提示弹窗确认按钮像素定位与工程就绪窗口聚焦。
- 真 API 实测：DeepSeek `deepseek-chat` 自主选型 C25804×2 + C124375，真库核验 instock、系统库确认 1x2P/0603 10kΩ、独立 Critic 批准；自动连线后编辑器网表逐引脚比对 **3/3 器件、6/6 引脚、3/3 网络、差异 0**。PCB 导入阶段因 lceda-pro V4.1.140 层提示弹窗自动确认不稳定，本轮尚未取得端到端 REPRO_OK（如实披露，不宣称全流程完成）。
- 新增 `tests/test_v18.py` 11 项；全量离线护栏 16 套件 309/309。

**2027-01-01 修订（智能体链路端到端 REPRO_OK 已取得）**：v39 运行一把过——弹窗自动确认根治（gdigrab+PIL 定位蓝色确认按钮 + 点击后二次抓帧验证，固化 `_win_click_confirm`）；查明并修复 3 项上游问题：① CLI `invoke` 回执 120s 必超时但导入实际完成 → 新增 `_poll_pcb_components` 以编辑器 PCB 真实器件数判定（报告如实标注 `editor_state_polled`）；② `lc.cli("stop")` 不杀 Electron 进程树（实测残留 5 个脏进程挂死项目数据 API）→ 复跑前 `taskkill /F /IM lceda-pro.exe` 全杀；③ 冷启动后立即打开新工程 render 偶发未就绪 → `JS_ENSURE` 4 次重试 + 弹窗兜底。另固化边界 6：`tests/run_all.py` 自动清除 `LCSC_MCP_TOKEN`/`LLM_API_KEY`，离线护栏不随启动环境漂移（16 套件 309/309）。端到端数据：LLM 规划 1 轮、Critic 批准、放件 3/3、自动连线 3/3 全 `auto=true`、网表 0 差异、PCB 导入 3 器件、自动布局/布线 3/3、官方校验 0 error、重开复核网表 0 差异 + DRC 0 违规，全程 4 分 55 秒；证据 `evidence/wishful_agent/`。画布截图边界：编辑器仅 `getCurrentRenderedAreaImage` 一条图像通道，窗口被完全遮挡时返回静止黑帧，截图需窗口真实前台（如实披露）。

## v1.7（2026-12-31，真复刻：在嘉立创EDA 里重造一块板）

### 1. 新增（真复刻闭环）

| # | 改动文件 | 内容 | 验证结果 |
|---|---|---|---|
| 1 | `src/repro.py` | 纯逻辑模块（零网络/零 LLM）：`netlist_of(ir)` 取网表；`netlist_diff(a,b)` 逐引脚比对（器件/引脚/网络**同名**严格判定，宁严勿松）；`normalize_generated_source(text)` 对编辑器保存产物做 schema 补齐（ATTR.bold/italic、PAD.display/padLen、PAD_NET.padLen、PRIMITIVE.display、PREFERENCE.preferenceConfig）并修复尾记录缺 `\|`，幂等 | `tests/test_v17.py` 8/8 PASS |
| 2 | `scripts/repro_board.py` | 真实驱动（lceda-pro CLI）：`createProject` 新建工程 → 按立创编号 `lib_Device.getByLcscIds` 取真实器件 → `sch_SourcePrimitiveComponent.add` 放置 + `sch_SourcePrimitiveWire.add` 带网络名导线 → `sch_Netlist.getNetlist` 与源工程逐引脚比对 → 打开 PCB `importChanges(force)`（自动点掉层提示框）→ 板框折线（层 11）→ `autoLayout` → `autoRouting({optimization: COMPLETION})` → 保存 → 关会话做归一化 → 官方 `format validate` → 重开工程复核网表与严格 DRC → 写报告 / 归档 / 截图 | `demo_sensor` 实测 `REPRO_OK`：网表 3 器件/6 引脚/3 网络差异 0，布局 3/3、布线 3/3（5 段走线），DRC passed 0 违规，校验 SCH/PCB 0 error |
| 3 | `data/samples/demo_sensor.eprj3`、`demo_sensor.repro.json` | 源样例（3 器件/3 网络/无料号/未布线）+ 复刻规格（真实料号 C25804×2、C124375 与布局/导线/板框） | 规格内料号均经 lceda 系统库解析为真实器件 |
| 4 | `data/samples/demo_sensor_repro_result.eprj3`、`demo_sensor_repro_report.json` | 一次真实复刻产物（lceda 工程，含 `*.raw_editor_saved`）与报告 | `test_v17` 读回校验：网表等价、层数=2 |

### 2. 修复

| # | 改动文件 | 缺陷 | 修复 | 验证 |
|---|---|---|---|---|
| 5 | `src/readers/eprj3_reader.py` | `_count_copper_layers` 只按 `layerType` 计数：lceda 模板写出 32 个 `use=false` 的 Inner 占位层 → 2 层板被读成 **34 层**（C 维会多扣 2 分） | 只统计 `use != false` 的铜层（缺 `use` 的旧夹具按启用计） | `test_v17` V17-3：复刻 PCB 层数=2 且原文件含未启用内层；既有套件全过 |
| 6 | 编辑器保存产物（运行时） | ① 缺官方校验器必填字段（`SCHEMA_REQUIRED` 10+ 条）；② PCB 文件最后一条 GND 走线记录缺终止符 `\|` → 重开丢该段、DRC 2 处 `No Connection` | `repro.normalize_generated_source` 归一化（只补缺失键 / 补 `\|`，保留 `*.raw_editor_saved`） | 归一化后校验 0 error、重开 DRC passed、走线 5 段 |

### 3. 口径与边界

- 新增边界 11（真复刻）：只覆盖小型单页板；布局/布线用 lceda-pro 内置自动引擎；未产出 Gerber；本机 V4.1.140 在「关闭→归一化→重开」后 **PCB 画布渲染异常**（数据/网表/DRC/校验均正常；同会话内渲染正常，未归一化副本重开同样不显示，非归一化引起）——如实披露，不宣称画布显示已解决。
- `tests/run_all.py` 纳入 `test_v17.py`：总入口 **15 套件 298/298**（v1.6 290 + 8）。既有断言 0 处改动。

## v1.6（2026-12-30，006：D 维制造文件真实证据与满分披露口径）

### 1. 问题与修复

- 评委复核指出 `D=25`、`M=25` 满分须有公式与逐项证据，`C=13/15` 扣 2 分须说明。核查发现 `D` 维 `fab_files` 5 分原仅由 `src/repair.py::_apply_docs` 内存布尔置位，`src/docgen.py::persist` 只落盘 4 个 Markdown，没有第 5 项实体产出，属占位满分风险。
- `src/docgen.py`：新增 `_fab_doc(ir)`，从 BoardIR 实测几何（线宽/间距/钻孔/PTH 环宽四类样本数与最小值）、只读工艺快照（`default_profile()`、`snapshot_info()`）确定性生成 `FAB.md`（制造文件与制板参数说明），并诚实披露「不含 Gerber/Excellon 实体文件，须由 EDA 导出，本引擎不伪装已生成」；`fact_check` 增加 `FAB` 事实头与四类样本数/最小值一致性校验；`persist` 改为落盘 5 个文件（含 `FAB.md`）；`generate()` 返回新增 `fab` 键。
- `src/repair.py::_apply_docs`：`fab_files` 置位绑定 `'fab' in ir.documents.content`（且已通过事实自检），无真实正文则不置位、D 实得 20.0，绝不拿 5 分占位。

### 2. 口径变更（显式列出，无静默改断言）

| 测试 | 原断言 | 新断言 | 理由 |
|---|---|---|---|
| `tests/test_v12.py` D2-3 | `人审落盘 4 文件且事实头一致`，列表 `['ASSEMBLY.md','BOM.md','README.md','TEST.md']` | `人审落盘 5 文件且事实头一致（v1.6 显式口径变更：含 FAB.md）`，列表加入 `FAB.md` | D 维制造文件项由内存布尔置位改为真实 `FAB.md` 落盘 + 事实自检绑定，消除占位满分 |

- 评分公式、各类分值、M 维与 C 维阈值均未改动；`pic_programmer` 真 API 终态 RI 仍为 98.0（D25/S35/M25/C13），但 D=25 现有 5 项可打开核对的实体文档支撑。

### 3. 护栏与真 API 证据

- 新增 `tests/test_v16.py` 6 项（FAB 正文/五文件落盘/篡改事实与实测值拒绝/无 FAB 正文 D=20/有正文 D=25/主线与桌面 core 逐字节一致）；`tests/run_all.py` 由 13 套件 284 项扩为 **14 套件 290 项**，主线与桌面版各 290/290、两次逐字节一致；变异 10/10 KILLED。
- 桌面真 API 重跑（19:54:30–19:55:09）：`real_api={'llm': True, 'lcsc': True}`，56/56 实时 `instock`，5 个真文档落盘（`D:\ChipRevive\data\reports\20261230_195449_pic_programmer_docs\`），RI 73.0→98.0；报告 `D:\ChipRevive\data\reports\20261230_195509_pic_programmer.json/.md`。

## v1.5（2026-12-30，005：能力快照只读基线与 D30 完整落地）

### 1. 能力快照只读基线（004-2 复核与修复）

- `scripts/fetch_capabilities.py`：重新解析 JLCPCB 能力页原文的 **1oz/2oz × 1-2L/4L+** 四组最小线宽/间距（0.10/0.10、0.09/0.09、0.16/0.16、0.15/0.15 mm），写入 `source_exact` 与逐档 `source_excerpt`，全部标 `derivation='page_exact'`；快照 `sha256` 改为对「除 sha256 自身外全部快照内容」做规范序列化哈希（原先只覆盖 `profiles`，元信息篡改不被发现）。
- `src/process_capability/rules.py`：内置常量同步为 4 档原文值并新增 `JLCPCB_MULTILAYER_2OZ`；`load_snapshot` 全文件 sha256 + 结构校验，篡改阈值/原文/更新策略/sha256、坏 JSON、空 profiles 一律返回 `{}` 回退内置；`select_profile` 改为层数+铜厚双维度精确匹配，修复 `select_profile(4,'2oz')` 错选 `2oz_1-2L` 档；`snapshot_info` 增加 `source_exact`/`profiles_count`/`integrity`。
- `src/orchestrator.py`、`app/backend.py`：报告新增 `capability_snapshot` 字段，显式披露实际生效快照的 source/version/fetched_at/sha256/integrity，运行时只读、不联网、不自动更新。

**口径变更（显式列出，无静默改断言）**：默认评估档 `JLCPCB_FR4_1oz_1-2L` 仍为 0.10/0.10 mm（默认档与 `pic_programmer` 真 API 评分数值不变）；另三档由推算/保守值校正为页面原文：`1oz_4L+` 0.10→0.09、`2oz_1-2L` 0.15→0.16、`2oz_4L+` 新增 0.15，2oz PTH 环宽 0.20→0.254。原因：原 2oz 档比板厂原文宽松 0.01mm，会误判 0.15mm 线宽可制造；原 4 层 2oz 无对应档会错选 1-2L 门槛。既有 264 项断言全绿，无需改动。

### 2. D30 完整矩阵与载流/阻抗联立（004-3 补全）

- `src/solver.py`：新增 `ipc2152_full_matrix()` 输出完整 8 组（1oz/2oz × 外层/内层 × 1-2L/4L+）；新增 `_width_for_impedance()` 与 `solve_stackup_constraints()`，将 IPC-2152 反解线宽与叠层单端/差分阻抗联立，给出共同可行线宽或如实报冲突诊断，全部标注 `assumed=True`。
- `src/experts/board_experts.py`：`StackupImpedanceExpert` 在 `metrics` 输出 `ipc2152_full_matrix`、`stackup_co_design`，并在 `stackup_manufacturability` 附加 `snapshot_sha256`、`page_exact_key`、`page_exact_limit`、`page_exact_ok`；原文极限不满足时记 `D30-01` 警告。

### 3. 护栏

- 新增 `tests/test_v15.py` 20 项（全文件 sha256、6 类篡改回退、4 档精确选档、报告披露、8 组矩阵单调性、载流/阻抗可行与冲突两态、专家层原文极限联动）；`tests/run_all.py` 由 12 套件 264 项扩为 **13 套件 284 项**，0 处既有断言改动。
- 确定性两遍逐字节一致；变异 10/10 KILLED；Node 2 夹具 `0 error/0 warning`；卫生扫描 0 命中、零第三方依赖。

## v1.4（2026-12-30，指挥单 004 未完成任务收口）

### 1. 004-1 S 维非采购件口径与显式审批机制

- `src/scoring.py`：新增 `is_procurement_component` / `procurement_components`；安装孔（`MountingHole:`）、焊盘跳线（`Jumper:SolderJumper`）、基准点（`Fiducial:`）、丝印（`Logo:`）属 PCB 工艺结构件而非 BOM 采购件，从 S 维现货率分母排除，并在详情中透明披露「排除非采购件 N」。空 footprint 仍按采购件处理，既有测试口径不变。
- `scripts/build_pic_partno_map.py`：按真实立创 MCP 严格匹配补入 J1 `DB9-FEMAL` → `C77831`（蓝色 D-Sub 母 9P 插件，充足 5646），sidecar 精确核对由 38/63 升至 **39/63**；非采购件 7 个（P101–P106、JP1）与其余 17 个待确认采购件如实留空。
- `src/partno.py`：新增 `load_partno_approval` / `load_verified_partno_map` 与 `<stem>.lcsc_approval.json` 契约。审批必须逐项具备 `status='approved'`、`approved_by`、`reason` 且 `product_code` 为真实立创编号并现货；缺字段/未批准/无库存一律拒绝并记 `PARTNO_APPROVAL_REJECTED`。`orchestrator.py` 与桌面 `app/backend.py` 均改为合并加载；**默认不生成审批单，绝不擅自批准型号/封装变更**。
- `scripts/build_partno_review.py` 与 `scripts/apply_partno_approval.py`：生成 8 组真 MCP 现货候选（`A/B1/B2/C1–C5`）+ 2 组需指挥端给出明确型号/容量（`C6=C4=0`、`C7=D10=SCHOTTKY`）的审批清单 `docs/pic_programmer_partno_review.md`；审批单须带 `--approved-by` 且 `--override` 料号经真 MCP 现货核对才写入。

### 2. 004-2 启用板厂能力快照只读基线

- `scripts/fetch_capabilities.py`：修复主线输出路径（`core/` → `src/`，兼容桌面 `core/`），真实抓取 JLCPCB 能力页（HTTP 200，原文「Min. track width and spacing (1 oz) 0.10 / 0.10 mm」），快照 `src/process_capability/capabilities_snapshot.json` 含 `source/version/fetched_at/sha256/source_excerpt/update_policy` 与 `derivation`（页面精确值 vs 1oz×1.5 推算），仅人工执行时联网刷新。
- `src/process_capability/rules.py`：新增 `default_profile()` 与 `snapshot_info()`；`m_score.py` 默认走只读快照。快照阈值与内置常量逐项一致，故评分数值不变，来源升级为可追溯版本 `2026-12-30`；篡改 sha256 的快照被拒绝并回退内置。

### 3. 004-3 D30 扩展：IPC-2152 多层板/2oz 矩阵与叠层差分联动

- `src/solver.py`：新增 `ipc2152_matrix_factor` / `ipc2152_capacity_matrix` / `required_width_ipc2152` / `stackup_impedance`，给出 1oz/2oz × 外层/内层 × 1-2L/4L+ 一阶散热修正矩阵与 2 层微带、4+ 层带状线差分阻抗联动；所有经验系数显式标注 `assumed`，不冒充板厂认证值。既有 `ipc2152_capacity` / `capacity_range` 签名与数值不变。
- `src/experts/board_experts.py`：`LayoutExpert` 与 `StackupImpedanceExpert` 接入上述矩阵与可制造性校核（对照 `select_profile` 的最小线宽/间距），只写入 `metrics`，不改动既有 proposals/findings 语义。

### 4. 口径变更（显式列出，非静默改断言）

| # | 断言位置 | 旧口径 | 新口径 | 依据 |
|---|---|---|---|---|
| 1 | `tests/test_v13.py` V13-16 | sidecar 38 条 | 39 条 | 004-1 真 MCP 精确补入 J1 `C77831` |
| 2 | `tests/test_v13.py` V13-20 | S=21.1（38/63） | 公式化 `35×现货/56`（未批准 24.4，全部批准 35.0） | 004-1 排除 7 个非采购件 + J1 现货；004-4 指挥端显式批准 17 条 |
| 3 | `tests/test_process_capability.py` P2 | `DEFAULT_PROFILE in available_profiles()` 对象全等 | 同名 profile 阈值逐项一致 | 004-2 快照版本 `2026-12-30` 与内置 `2026-12-28` 元信息不同但阈值相同 |

### 5. 004-4 指挥端四组显式批准（最终版）

- 指挥端于 2026-12-30 明确批准 A/B/C/D 四组：A `BAT43` DO-35→SOD-123（`C19167`）、B `BC237`→`BC337`（`C328602`）与 `BC307`→`BC327`（`C47089394`）、C `U1/U5/U6` 具体型号（`C2688460`/`C646934`/`C9785`）、D `RV1`→`C48997938`、`P1`→`C474881`、`C4` 指定 100nF（`C249157`）、`D10` 指定 BAT43W（`C19167`）。
- `scripts/apply_partno_approval.py --groups A,B1,B2,C1,C2,C3,C4,C5 --approved-by "指挥端（2026-12-30 四组确认）" --override C4=C249157,D10=C19167` 生成 `data/samples/pic_programmer.lcsc_approval.json`（17 条，每条含 `approved_by + reason` 与真 MCP 现货字段）；两处 override 料号均经真 MCP 按编号精确命中现货。
- sidecar 39 + 审批 17 = **56/56 BOM 采购件全现货**，S=**35.0**，7 个非采购件保持排除；`tests/test_v14.py` 新增 V14-25 覆盖「无审批单 39/56=24.4」与「有审批单 56/56=35.0」两态可复现。

### 6. 护栏

- 新增 `tests/test_v14.py` 25 项；`tests/run_all.py` 由 11 套件 239 项扩为 **12 套件 264 项**，既有断言仅上述 3 处口径变更。
- 边界 8 更新为 v1.4 口径；`docs/runbook.md` §9 增补审批单与能力快照操作说明。

## v1.3（2026-12-30，指挥单 003 高优先两项）

### 1. 专家层可执行结构化几何提案（003-高1）

| 改动文件 | 行为变化 | 验证 |
|---|---|---|
| `src/geometry.py`（新增） | 抽出 `apply_geometry_payload` / `geometry_validator` / `geometry_key`，供 `RepairEngine` 与专家层共用；validator 在 Critic 回退模型下仍强制结构/越界/网络存在校验 | V13-1…V13-7 |
| `src/experts/base.py`、`src/experts/board_experts.py` | `Proposal` 增 `payload`；`LayoutExpert` 对实测低于 IPC-2221 阈值的电源网络产出可执行几何提案（`dimension='M'`、`dry_run=False`、稳定 `key`） | V13-3…V13-5 |
| `src/multiagent/orchestrator.py` | 几何提案经独立 Critic + validator + HITL 批准后真实写内存 BoardIR，同步 M 维线宽样本并按真实前后 RI 记 trace；默认 `AutoDeny` 不变；幂等去重 | V13-8…V13-13 |
| `src/orchestrator.py` | `run_multiagent_pipeline(..., hitl=None, approve_geometry=False)` 与 CLI `--approve-geometry`；报告显式记 `geometry_approval`；仅批准内存 IR，不物化 `.eprj3` | V13-14/V13-15 |

### 2. 已核对真实立创编号 sidecar 与线上契约第 4 处补丁（003-高2）

| 改动文件 | 行为变化 | 验证 |
|---|---|---|
| `scripts/build_pic_partno_map.py`（新增） | 真立创 MCP 按「型号/参数 + THT 封装 + 现货」三项核对，仅写入 38/63 条通过者到 `data/samples/pic_programmer.lcsc_map.json`，全量证据落 `reports/pic_programmer_partno_evidence.json` | 38/63 真核对，25 条未匹配诚实留空 |
| `src/partno.py`（新增） | `load_partno_map` / `inject_partno` / `supply_from_verified_map`；只接受 C 开头真实编号与现货条目，未列入者保持 `unknown` | V13-16…V13-21 |
| `src/orchestrator.py`、`app/backend.py` | `run_pipeline` 支持 sidecar 注入；`run_auto_supply_pipeline` 与桌面后端先注入真实编号再实时查料 | 离线快照 `pic` S=21.1（35×38/63，不虚增） |
| `src/lcsc.py` | `_products` 兼容线上真实字段 `result.searchResult.items[].productVO`（v1.1 补丁只认 `productRecordList`），修复真查料 `instock` 判为 `unknown` 的问题 | 真查料 `C410695`/`C111887`/`C3058`/`C663569` 全部 `instock`；契约桩 14/14 |

### 3. 口径变更

本批**无既有测试断言改动**（0 处）；新增 `tests/test_v13.py` 25 项，
`tests/run_all.py` 由 10 套件 214 项扩为 11 套件 **239** 项。
边界 8 记录 25 个含糊/无现货器件不可臆造的原因；`docs/runbook.md` §8 增补操作说明。

### 4. v1.3 实测证据

- 离线确定性：全量 11 套件 239/239；`pic` 快照 RI 59.1→84.1、S=21.1（35×38/63）。
- 桌面真 API 端到端（2026-12-30 17:39–17:40，DeepSeek + 立创 MCP，86s）：
  38 个真实料号逐件实时查料**全部 `instock`**，25 个无料号诚实
  `UNRESOLVED_NO_PARTNO`；`real_api={'llm': True, 'lcsc': True}`；
  4 个真文档落盘；RI **59.1→84.1（可直接复刻）**，S=21.1 不虚增；
  报告 `D:\ChipRevive\data\reports\20261230_174057_pic_programmer.json/.md`。

## v1.2（2026-12-29，指挥单 002 满级回升）

### 1. P0 组 11 项（D1/D2/D4/D5/D6/D9/D10/D11/D13/D17/D24）

| 编号 | 改动文件 | 行为变化 | 验证 |
|---|---|---|---|
| D1 | `src/scoring.py`（新增 `supply_by_ref`/`supply_stats`）、`src/experts/transform_experts.py` | 生产者与消费者统一走 `supply_by_ref`；`ref`/`lcsc`/`mpn` 三键统一可查；重复 lcsc 引用与缺 ref 记显式诊断；S 明细披露 unknown 与无料号数 | `test_v12.py` D1-1…D1-5；两器件全现货 S=35.0、一停产 17.5 |
| D2 | `src/board_ir.py`、`src/docgen.py`、`src/repair.py` | `Documents.content` 承载真实 LLM 正文；`fact_check` 校验事实头/BOM 行数；`persist()` 经人审落盘 README/BOM/ASSEMBLY/TEST 四文件，失败记 `DOC_FACT_MISMATCH` | 桌面真 API 实测 4 文件落盘，README 含「63 器件 · 111 网络 · 3 层板」；D2-1…D2-4 |
| D4 | `src/board_ir.py`、`src/readers/kicad_reader.py`、`src/repair.py` | `Net`/`Component` 新增 `min_width_mm`；reader 记录逐网络最小线宽；`Change.payload` 携带 `net/from_mm/to_mm/basis`，目标线宽由 `solver.required_width` 实算，`_apply_geometry` 真正改 IR 并重算 M | D4-1…D4-3；2A/1oz/ΔT10 目标 0.781mm，无电源网络记 `NO_POWER_NETWORK_GEOMETRY` |
| D5 | `src/repair.py`、`src/orchestrator.py`、`src/multiagent/orchestrator.py` | `refine(..., supply=None)` 贯通评估与报告，`run_pipeline` 透传 supply | D5-1/D5-2；`refinement.start_ri == initial.ri` |
| D6 | `src/lcsc.py`、`app/backend.py` | 查询键只取 `lcsc`/`mpn`，禁止用 `comp.value` 模糊查料；无料号记 `UNRESOLVED_NO_PARTNO` 且不进映射 | D6-1…D6-3；`pic` 63 条诊断、S 明细「63 器件无料号，S 不可评」；见 `docs/known_boundaries.md` 边界 7 |
| D9 | `src/multiagent/critic.py` | 结构化 JSON 裁决（approve/reject + issues + evidence），解析失败保守拒绝；`CriticVerdict.evidence` | D9-1…D9-4；桌面真跑 `CRITIC_REJECTED_CHANGE` 4 条 |
| D10 | `src/llm_client.py`、`src/repair.py`、`src/multiagent/orchestrator.py` | 红蓝独立角色实例（`get_llm(role='independent_critic')` 低温 0.0），`critic_independent` 进报告；多 Agent 写操作前经 `Critic.review` | D10-1…D10-3；拒批时 writer 操作 0 条 |
| D11 | `src/multiagent/orchestrator.py` | 修正治理反转：`dry_run` 只登记不审批；真实提案经 HITL 批准才 apply，拒批记 `WRITE_DENIED_BY_HITL` 且不中断全链 | D11-1…D11-3 |
| D13 | `src/process_capability/m_score.py` | 固定分母 25，缺失类别记 0 并披露 `coverage=已评类别分值和/25`，杜绝缺类归一化满分 | D13-1…D13-3；`demo_sensor` M 25.0→18.0（D14 补间距后） |
| D17 | `src/experts/board_experts.py`、`src/experts/review_experts.py` | 仿真优先取 `ir.nets[*].min_width_mm` 实测线宽；无实测时标 `assumed=True` 且 severity 降 `info`；电流优先级 context→器件耐流推断→情景假设 | D17-1…D17-4；`pic` SIM-01 仍 critical 但 `assumed=False`，追到 `/pic_sockets/VCC_PIC` 0.35mm |
| D24 | `src/repair.py` | `Change.key` 稳定幂等键（dimension\|target\|from→to），`submitted` 集合去重，重复记 trace `duplicate-skipped` | D24-1/D24-2 |

### 2. P1 组 15 项（D3/D7/D8/D12/D14/D15/D16/D18/D19/D20/D21/D22/D23/D25/D26）

| 编号 | 改动文件 | 行为变化 | 验证 |
|---|---|---|---|
| D3 | `src/scoring.py` | `DOC_ITEMS` 补足 2 分（6+6+5+5+3=25），D 维上限回到 25 | D3-1/D3-2；`pic` final D=25、RI 63.0 |
| D7 | `src/lcsc.py`、`src/scoring.py` | 识别 `stock/quantity/stockCount/inventory/available/stockQty` 与 `data.*` 嵌套；`unknown` 计数进 S 明细 | D7-1…D7-3 |
| D8 | `src/lcsc.py` | 替代判定校验 `product_code` 差异与可购状态 | D8-1…D8-3 |
| D12 | `src/orchestrator.py`、`src/multiagent/orchestrator.py` | 新增 `--multiagent` / `run_multiagent_pipeline`；收敛改为「无有效变更或达标」 | D12-1；CLI 产出 `dag_layers=5`、`trace=11`、`critic_independent=True` |
| D14 | `src/readers/eprj3_reader.py` | 同层铜箔/焊盘 AABB 最近间距（近似、抽样上限 400），`clearances_mm` 不再恒空 | D14-1/D14-2；`demo_sensor` 间距从 0 条变为已评估 |
| D15 | `src/readers/kicad_reader.py` | KiCad 设计规则值移入 `design_rule_clearances_mm`，`clearances_mm` 改为焊盘 AABB 实测间距（近似） | D15-1；`pic` 间距样本 2→157 处 |
| D16 | `src/process_capability/rules.py`、`scripts/fetch_capabilities.py` | 3 档 profile（1/2L 1oz、4L+ 1oz、1/2L 2oz）带 `fetched_at`；`select_profile` 按层数/铜厚选档；离线刷新脚本产出带 `sha256` 快照，运行时只读 | D16-1/D16-2；3 层板选 4L+ 档 |
| D18 | `src/lcsc.py`、`src/mcp_gov/governance.py` | 查料接受 `governed` 客户端，校准读工具动态注册进 allowlist，启用熔断与参数校验 | D18-1…D18-3 |
| D19 | `src/mcp_client.py` | 401→`TokenProvider.refresh_token()`→重试 1 次；429/5xx/URLError 指数退避；SSE 聚合全部 `data:` 事件 | D19-1…D19-3 |
| D20 | `src/writers/real_writer.py` | `apply()` 成功语义 = 已提交 + `waitForPersistReady` + `waitForAllDocsConsistent`，否则抛「已提交未确认」 | D20-1 |
| D21 | `src/writers/real_writer.py` | `write_project` 支持 `verifier` 写后重读语义校验，不一致判 `inconsistent` 并记录 `last_good_operations` 补偿状态 | D21-1 |
| D22 | `src/orchestrator.py`（v1.1 已落地，v1.2 汇总） | 报告 `diagnostics` 汇总 reader/lcsc/upgrade 全部事件 | D22-1；`pic` 报告 9 条诊断（含 2 条 `KICAD_BAD_NUMBER`） |
| D23 | `src/orchestrator.py`（v1.1 已落地，v1.2 复核） | `--auto-supply` 单命令自动查料与无凭证诚实降级 | CLI 实测 `exit=0`、降级提示、RI 38.0→63.0 |
| D25 | `src/repair.py`、`src/docgen.py` | 文档落盘必经人审；无 hitl 不落盘但内存置位路径保持 | D25-1；桌面 GUI 显式点击运行视为本次人审授权 |
| D26 | `src/experts/base.py`、`src/writers/real_writer.py` | `Proposal` 增 `approved/dimension/key`；`RealCLIWriter.apply` 对缺字段给 `WRITE_CONTRACT_UNSUPPORTED` | D26-1/D26-2 |

### 3. P2 组 5 项（D27–D31）

| 编号 | 改动文件 | 行为变化 | 验证 |
|---|---|---|---|
| D27 | `src/mcp_gov/circuit_breaker.py` | `adaptive_from(latencies, error_rate, n)` 由 P95 延迟与错误率推导 `recovery=max(30,4×P95)`，默认值不变 | D27-1 |
| D28 | `src/scoring.py` | `ComplexityProfile` 阈值数据化 + 可注入密度项；默认档与历史逐字节一致 | D28-1/D28-2 |
| D29 | `src/readers/kicad_reader.py`、`src/readers/eprj3_reader.py` | 封装属性无法判定记 `unknown` 与诊断（不再猜 THT）；缺封装索引记 `EPRJ3_UNKNOWN_MOUNT` | D29-1；`pic` 7 个 `exclude_from_bom` 归 unknown |
| D30 | `src/solver.py` | 增 IPC-2152 查表插值互校、`capacity_range` 区间、带状线/差分阻抗；1mm/1oz/ΔT10 仍 2.39 A | D30-1…D30-3 |
| D31 | `src/multiagent/orchestrator.py` | `trace.add` 记录步骤真实前后 RI，不再恒 0 | D31-1、A12 |

### 4. 口径变更（既有测试断言同步，共 7 处，原断言/新断言/理由）

| 测试 | 原断言 | 新断言 | 理由 |
|---|---|---|---|
| `run_tests.py` T2 | `res.final_ri == 61` | `== 63` | D3 将 D 满分从 23 补至 25 |
| `test_process_capability.py` P2 | `len(profs) == 1` | `>= 2` 且元信息完整 | D16 多档工艺 profile |
| `test_process_capability.py` P9 | 仅孔 → `s9.score == 25.0` | 孔+环宽 → `11.0` + `coverage=0.44` | D13 固定分母 25、缺类记 0 |
| `test_multiagent.py` A6 | `_FakeModel.chat` 返回 `"ok"` | 返回结构化 approve JSON | D9 解析失败保守拒绝 |
| `test_multiagent.py` A12 | `start_ri == final_ri` | `final_ri >= start_ri` 且 trace 前后非恒 0 | D12/D31 原则性修正 |
| `test_lcsc_contract.py` C10–C13 | `_ir()` 无 lcsc（用 value 查料） | `_ir()` 带 `lcsc='C2906982'` | D6 禁止器件值当料号；诊断断言语义不变 |
| `test_v11.py` V3/V4/V5/V7/V8 | demo RI `40.0/63.0` | `33.0/58.0` | D13 固定分母 + D14 补间距后 demo M=18.0（coverage=0.72） |

### 5. v1.2 最终护栏数字

- 全量 Python 测试：**10 套件 214/214**（既有 143 + 新增 `test_v12.py` 71），凭证隔离口径连续两次输出逐字节一致
- 变异测试：**10/10 KILLED**（M9 片段随 D26 契约同步为 `if not change.approved:`）
- Node `validate-source.js`：2 个 `.epcb2` 夹具均 `ok=true`、`error=0`、`warning=0`
- 零第三方依赖、无密钥落盘、工作树无 `__pycache__`/`.git`/`_backup`/临时文件
- 桌面真 API 实测（DeepSeek + 立创 MCP）：`pic` RI 38.0→63.0，4 个真文档落盘，`critic_independent=True`，诊断 5 类共 78 条
- 基线样本 `reports/pic_programmer_report.json` 与 `pic_programmer_wishful.json` 已重生成，v1.1 旧样本移入 `reports/archive/`

## v1.0（2026-12-28，云端基线）

- 基线包：`chiprevive_cloud.zip`，454,101 字节，SHA256 `9ab78dace17d61d86d19ee021c411facf39beaa2e0d2aef64758d78851c9b10d`。
- 内容：M1–M7 模块、C1–C15 修复、7 套件 119 项离线测试、变异测试 10/10 KILLED、Node 格式校验器与 `docs/runbook.md`。
- 边界：云端代码路径不触达真实落盘；真实 LLM/MCP/回写能力由本机接线；`src/lcsc.py` 按假设的工具契约编写（见上表 v1.1 修补）。
