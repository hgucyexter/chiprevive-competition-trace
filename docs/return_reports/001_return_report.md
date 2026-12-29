# ChipRevive 回令 001（致云端）

- 日期：2026-12-29
- 执行方：workbuddy（本机 Windows）
- 对应指挥单：ChipRevive 指挥单 001
- 本机工作区：`C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/`
- 活代码主线：`chiprevive_cloud/`（v1.1）
- v1.0 云端基线：`chiprevive_cloud.zip`，454,101 字节，SHA256 `9ab78dace17d61d86d19ee021c411facf39beaa2e0d2aef64758d78851c9b10d`
- v1.1 回传包：`chiprevive_cloud_v1.1_20261228.zip`，136 条目，458,697 字节，SHA256 `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22`
- 凭证说明：所有凭证仅经环境变量或当前用户可读凭据文件注入；本报告及回传包内**不含任何密钥或 token 值**。

---

## 一、执行总览与红线

指挥单 001 的 **A、B1、B2、C、D 全部完成**，v1.1 回传包已生成并刷新 SHA256。交接单 §5 ①–⑤ 的实测证据见同目录 `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md`（第 1–8 节），指挥单 001 的增量结果见该文件第 9 节与下文。

红线遵守情况：
- 未自动下单或付费；
- 未硬编码任何凭证；
- 未把 Mock / DryRun / FallbackLLM 冒充真实能力；
- 未把目标值写成已实测值，受阻项如实记为边界与 Diagnostics；
- 所有真实写入均经用户 HITL 明确批准（批准文件 `local_wiring/approval.json`、`approval_e2e.json`）。

源码分叉范围：`chiprevive_cloud/src/lcsc.py`（契约补丁）、`src/orchestrator.py`（B1/B2）、`tests/run_all.py`、`tests/test_lcsc_contract.py`、`tests/test_v11.py`、`reports/pic_programmer_report.json`、`docs/known_boundaries.md`、`docs/runbook.md`、`CHANGELOG.md`。其余云端业务代码、测试与文档零改动。

---

## 二、任务 A：线上真实 MCP 契约补丁并入与回归

线上 `https://agent.szlcsc.com/mcp`（OAuth 2.0 + PKCE S256 直连，`list_tools` 返回 14 个真实工具）与 v1.0 基线存在三处契约不符，均已在 `src/lcsc.py` 修补，改前备份 `%TEMP%\lcsc_pre_contract_patch.py`：

1. **工具校准误命中**：原 `search_keywords=('search','product')` 会误选 `search_channel_products`。修补：`LEGACY_SEARCH_ALIASES` 加入 `search_components`、`LEGACY_ALT_ALIASES` 加入 `find_alternatives`，精确别名优先，保留 C6/C7「无 `names[0]` 兜底、未命中显式抛 `ToolNotFoundError`」。
2. **替代料入参不符**：真实 `find_alternatives` 必填 `product_code`（C 开头商品编号）且禁止 `keyword`。修补：`check_part` 以 `{'keyword': part_number, 'page_size': 5}` 调 `search_components`，仅在精确型号无货且拿到 C 开头编号时以 `{'product_code': code, 'limit': 5}` 调 `find_alternatives`，经 `mcp_gov.validate_arguments` 校验。
3. **响应结构与编码不符**：真实响应为 `content[0].text` 内嵌 `result.searchResult.productRecordList[].productVO.stockStatus`，且 GBK 中文以 latin1 字节回传（「充足」→ `³ä×ã`）。修补：新增 `_decode_status` / `_norm` / `_products` / `_classify`，还原中文、解析 `productRecordList`、按严格口径判定（精确料号/型号+现货=`instock`；模糊命中+现货或精确型号有替代=`alt`；证据不足=`unknown`，不臆断 EOL，符合 C8），保留 `_status_from_product` 扁平结构兼容与 `Diagnostics` 非静默记录（C9）。

原生 `LCSCSupply` 直连实测：

| 工程 | 映射 | instock / alt / unknown / eol | RI | 诊断 |
|---|---|---|---|---|
| pic_programmer | 62/63 | 1 / 50 / 11 / 0 | 55.2 → 78.2 | 1 条 `LCSC_PART_QUERY_FAILED` |
| demo_sensor | 3/3 | 0 / 3 / 0 / 0 | 61.0 → 84.0 | 无 |

离线契约桩 14/14 PASS（`tests/test_lcsc_contract.py`）。证据：`local_wiring/reports/direct_mcp_e2e.json`、`patched_native_lcsc.json`。

---

## 三、任务 B：B1 自动查料 CLI 与 B2 报告诊断/测试扩编

**B1**：`src/orchestrator.py` 新增 `--auto-supply` 与 `run_auto_supply_pipeline(path, supply_client=None)`，单命令执行「解析 → `LCSCSupply().build_supply_map(ir)` → `run_pipeline(path, supply=...)`」。无凭证时返回空映射、报告 `diagnostics` 记 `LCSC_SUPPLY_UNAVAILABLE`、CLI 打印降级提示，不伪装现货；`--auto-supply` 与 `--wishful` 互斥；`run_pipeline(supply=None)` 手动注入语义不变。CLI 降级实测 `exit=0`、S=0、RI 40.0。

**B2**：`run_pipeline` 返回字典新增 `diagnostics` 字段（取自 `ir.diagnostics.to_list()`，并支持合并外部诊断），既有 5 个报告字段不删不改；`reports/pic_programmer_report.json` 同步更新，新增 2 条 `KICAD_BAD_NUMBER` 可见诊断，RI 38.0→61.0 不变。测试扩编：`tests/test_lcsc_contract.py` 14 项 + `tests/test_v11.py` 10 项，`tests/run_all.py` 由 7 套件 119 项扩为 9 套件 143 项。

---

## 四、任务 C：新会话 PCB 画布重试与边界结论

使用全新编辑器会话重试 `dmt_EditorControl.openDocument` + `waitForDocumentReady`，约 26s 成功（旧会话 60s 超时未复现），`pcb_PrimitiveComponent.create` 成功放置器件（primitiveId `a815f2c0440404d6`）。但 `sch_SourceDocument.waitForPersistReady` / `sch_Document.waitForAllDocsConsistent` 通过后磁盘 `.epcb2` 未更新；显式 `activateDocument` + `pcb_Document.save()` 才落盘（11,408 → 32,880 字节）。

保存产物与 ChipRevive 行式 codec 及官方校验器不兼容：reader 解析为 4 器件/4 网络/8 焊盘（新增空值 R1），官方 `format validate` 报 3 个 `SCHEMA_REQUIRED`（缺 `display`）；删除探针后保存导致 `.epcb2` 第 62 行 `Eprj3FormatError: 缺少外壳/载荷分隔符 '||'`。

**结论**：PCB 画布回写未打通为可用通道，已关闭会话并将测试工程 `.epcb2` 复位为原始夹具（reader 3/3/6、`format validate` error=0）。完整日志见 `reports/pcb_canvas_retry_log.json`。当前可用真实回写通道为原理图 Source API（`SCH_SourcePrimitiveComponent.update` + 两个等待屏障，器件级实测 RI 54.0→77.0）。建议云端评估是否适配编辑器 V4.1.140 的 `.epcb2` 输出格式。

---

## 五、任务 D：最终质量护栏与已知边界

在最终 v1.1 代码状态上正式复验：

| 护栏项 | 实测结果 |
|---|---|
| 全量 Python 测试 | **9 套件 143/143**（14+48+6+10+18+13+10+14+10） |
| 确定性 | 凭证隔离口径连续两次运行输出**逐字节一致** |
| 变异测试 | **10/10 KILLED**（M1–M10） |
| Node `validate-source.js` | 2 个 `.epcb2` 夹具均 `ok=true`、`error=0`、`warning=0` |
| 依赖与卫生 | 零第三方依赖；无 `__pycache__` / `.git` / `_backup` / `.pyc`；无密钥落盘、无 TODO/NotImplementedError（抽象基类除外） |

**新增边界 6（离线测试须凭证隔离）**：本机已注入真实 `LLM_API_KEY` 与 `LCSC_MCP_TOKEN` 后，直接跑 `tests/run_all.py` 会失败——`run_tests.py` 有用例触达真实 DeepSeek（实测 HTTP 500 `internal_error`），`test_lcsc_contract.py` C14「无 token available=False」因真实 token 存在而失败（13/14）。这是离线桩与真实凭证环境冲突，非代码回归。离线验收统一在子进程清除 `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` / `LCSC_MCP_TOKEN` / `LCSC_MCP_REFRESH_TOKEN` 后执行，不改用户环境变量、不修改 C14 桩以掩盖冲突。建议云端评估是否为 C14 增加显式环境变量隔离。完整边界清单见 `docs/known_boundaries.md`（边界 1–6），`docs/runbook.md` §7 验收清单已同步更新。

其余边界摘要：编辑器索引 JSON 触发 `EPRJ3_BAD_INDEX_VERSION`；真实 LLM 输出非逐字节一致；自动查料无凭证降级；PCB 画布回写未打通；样例板 2 条 `KICAD_BAD_NUMBER` 诊断（不改输入样例）。

---

## 六、回传包、证据索引与云端待办

**回传件**（均在本机工作区根目录）：
- `chiprevive_cloud_v1.1_20261228.zip` — 136 条目，458,697 字节，SHA256 `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22`（顶层目录 `chiprevive_cloud/`，与 v1.0 基线包结构一致）
- `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md` — 本机接线与验证总报告（第 9 节为指挥单 001 增量）
- `chiprevive_return_report_001.md` — 本回令
- `chiprevive_all_artifacts_20261228.zip` — 含上述全部文件及 `local_wiring/` 适配层与实测证据的汇总包（供人工转存，凭证 0 命中）

**证据索引**：`local_wiring/reports/` 下含 `pic_programmer_real_supply.json`、`demo_sensor_real_supply.json`、`direct_mcp_e2e.json`、`patched_native_lcsc.json`、`component_roundtrip.json`、`e2e_with_diagnostics.json` 等；`chiprevive_cloud/reports/` 下含 `pic_programmer_report.json`、`pcb_canvas_retry_log.json`。

**建议云端决定**：
1. 是否将 v1.1 的 `src/lcsc.py` 契约补丁、`src/orchestrator.py` 的 `--auto-supply` 与 `diagnostics` 字段并入主线；
2. 是否适配 lceda-pro V4.1.140 的 `.epcb2` 输出格式（边界 4）与编辑器工程索引 JSON（边界 1）；
3. 是否为 `test_lcsc_contract.py` C14 增加环境变量显式隔离（边界 6）。

**可选未做项**：飞书共享箱仅完成插件安装，因需先发布飞书自建应用并经管理员审核，未授权、未上传；此项不影响 A–D 与回传包完整性。
