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

## v1.0（2026-12-28，云端基线）

- 基线包：`chiprevive_cloud.zip`，454,101 字节，SHA256 `9ab78dace17d61d86d19ee021c411facf39beaa2e0d2aef64758d78851c9b10d`。
- 内容：M1–M7 模块、C1–C15 修复、7 套件 119 项离线测试、变异测试 10/10 KILLED、Node 格式校验器与 `docs/runbook.md`。
- 边界：云端代码路径不触达真实落盘；真实 LLM/MCP/回写能力由本机接线；`src/lcsc.py` 按假设的工具契约编写（见上表 v1.1 修补）。
