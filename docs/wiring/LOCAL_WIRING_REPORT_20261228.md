# ChipRevive 本机接线与验证报告（回传云端 · v1.2）

- 日期：2026-12-29（v1.2 满级回升；v1.0/v1.1 历史记录见第 1–9 节）
- 当前版本：**v1.2**（指挥单 002 全部 D1–D31 完成）
- 执行方：workbuddy（本机 Windows）
- 本机工作区：`C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/`
- 工程根：`C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud/`
- 原始交付包：`D:/BrowserDownLoad/ChipRevive 云端工程包（转 workbuddy，含 docs_runbook.md，119 测试全绿）.zip`，454,101 字节，159 条目，SHA256 `9ab78dace17d61d86d19ee021c411facf39beaa2e0d2aef64758d78851c9b10d`
- 本机环境：Python 3.13.14、Node v24.14.0、嘉立创 EDA 专业版 V4.1.140
- 说明：所有凭证仅经环境变量或当前用户可读凭据文件注入，本文及工程文件中**不含任何密钥或 token 值**。

---

## 0. 一句话结论

交接单 §5 的 ①–⑤ 全部完成并有实测证据，⑥ 按红线保持人工下单；此外补齐了 Python 独立 OAuth 直连立创 MCP，并将线上真实工具契约的 3 处差异并入 `src/lcsc.py`（云端原交付包与本机工程由此产生一处源码分叉，见第 6 节）。

---

## 1. §5 ① 离线基线复验（全部对齐）

| 勾稽项 | 交接单预期 | 本机实测 |
|---|---|---|
| 全量 Python 测试 | 7 套件 119/119 | **119/119**（14+48+6+10+18+13+10） |
| Node `validate-source.js` | 2 夹具 `ok=true` | 均 `ok=true`、`error=0`、`warning=0` |
| 变异测试 | 10/10 KILLED | **10/10 KILLED** |
| 确定性（`cmp`） | 逐字节一致 | 一致（仅无凭证 FallbackLLM 条件下） |
| pic 解析 / RI | 63 器件 / 111 网络 / 3 铜层；38→61 | 全部一致 |
| demo_sensor 解析 / RI | 3 器件 / 3 网络 / 6 焊盘 / 2 铜层；10.16×5.08 mm；40→63 | 全部一致 |
| 许愿模式 | 13 专家 / 1 critical / 4 warning | 一致；1 critical 为样例板 `SIM-01` 载流超限（工程输入问题，非代码缺陷） |
| 求解器 | 2.39A / 0.78mm / 33.7Ω | 2.39A / 0.781mm / 33.7Ω |
| 第三方依赖 | 0 | 0（27 个 import 全为标准库或本地模块） |
| 工程卫生 | 无密钥/TODO/缓存目录 | 通过；`NotImplementedError` 仅抽象基类 |

---

## 2. §5 ② LLM 接线

- 注入用户级环境变量 `LLM_BASE_URL=https://api.deepseek.com/v1`、`LLM_MODEL=deepseek-chat`、`LLM_API_KEY`（密钥不落源码、报告、日志）。
- 实测 `get_llm()` 返回 `LLMClient(is_fallback=False)`，单次请求返回 `OK`；端到端 `orchestrator.py` 生成真实自然语言 README（非「【回退模式】」占位），RI 38→61，报告 JSON 密钥 0 命中。
- 影响：接入真实 LLM 后，文档与方案随模型输出变化，第 1 节「逐字节一致」结论仅适用于 FallbackLLM 模式，不再外推。
- 提醒：该密钥曾在对话中出现，建议轮换一次。

---

## 3. §5 ③ 供应链：两条真实路径均打通

### 3.1 方案 A：平台托管连接器查料注入 S 维

WorkBuddy 官方「立创商城」MCP 连接器完成 OAuth 并连接，实测 `search_components("STM32F103C8T6")` 返回 `C8734`/有货。由连接器真实查料形成逐器件证据表，经 `run_pipeline(path, supply=...)` 注入 S 维，严格口径：精确型号+现货=`instock`，同值/同系列/封装变体+现货=`alt`，证据不足=`unknown`（不臆断 EOL）。

| 工程 | 器件 | 现货 / 可替代 / 未知 | S 维 | RI |
|---|---|---|---|---|
| pic_programmer | 63 | 1 / 39 / 23 | 0 → 13.6 | 51.6 → 74.6 |
| demo_sensor | 3 | 0 / 2 / 1 | 0 → 14.0 | 54.0 → 77.0 |

逐器件证据：`local_wiring/reports/pic_programmer_real_supply.json`、`demo_sensor_real_supply.json`。

### 3.2 方案 B：Python 独立 OAuth 2.0 + PKCE 直连

- `local_wiring/lcsc_oauth_direct.py`：动态客户端注册（`https://passport.jlc.com/oauth/register`）、loopback 回调、S256 PKCE、`application/x-www-form-urlencoded` 换 token；token 写入 `%LOCALAPPDATA%\ChipRevive\lcsc_oauth.json`（icacls 限当前用户）并注入 User 作用域 `LCSC_MCP_TOKEN` / `LCSC_MCP_REFRESH_TOKEN`，支持 `--refresh`。授权码回调后本地监听立即关闭，浏览器随后刷新显示「拒绝连接」属正常现象。
- 实测 `MCPClient.initialize()` 返回 protocol `2024-11-05`，Bearer 鉴权通过，`list_tools()` 返回 **14 个真实工具**（含 `refresh_permission`），`LCSCSupply.available()=True`。
- 线上真实契约与 `src/lcsc.py` 存在 3 处差异（详见第 6 节），修补后原生 `LCSCSupply` 直连实测：

| 工程 | 映射 | instock / alt / unknown / eol | RI | 诊断 |
|---|---|---|---|---|
| pic_programmer | 62/63 | 1 / 50 / 11 / 0 | **55.2 → 78.2** | 1 条 `LCSC_PART_QUERY_FAILED` |
| demo_sensor | 3/3 | 0 / 3 / 0 / 0 | **61.0 → 84.0** | 无 |

证据：`local_wiring/reports/direct_mcp_e2e.json`、`patched_native_lcsc.json`。

---

## 4. §5 ④ lceda-pro 安装与 runner 注入

- 官方安装包 `lceda-pro-windows-x64-4.1.140.exe`（242,799,864 字节）静默安装至 `C:\Program Files\lceda-pro\lceda-pro.exe`。首次因参数引号误装到 `C:\Program\`，已卸载清理后重装。
- `lceda-pro doctor` 返回 `connected: true`、桥接 `4.1.140.8cc86230`；编辑器窗口已启动并登录（用户 `LCSC`，HALF_OFFLINE 半离线模式），工程白名单根目录 `D:\迁移\文档\LCEDA-Pro\projects`。
- 本机适配层均位于 `local_wiring/`，通过 `lceda-pro invoke` 调用真实扩展 API：
  - `lceda_runner.py`：`submit` → `eda.sch_SourcePrimitiveText.add`；`waitForPersistReady` → `eda.sch_SourceDocument.waitForPersistReady`；`waitForAllDocsConsistent` → `eda.sch_Document.waitForAllDocsConsistent`。
  - `lceda_component_runner.py`：器件级 `submit` → `eda.sch_SourcePrimitiveComponent.update`。
- 自建有内容测试工程：`D:\迁移\文档\LCEDA-Pro\projects\chiprevive-e2e.eprj3`（3 器件 R1 10k / R2 10k / J1 HDR2、3 网络、6 焊盘；原理图 3 器件由扩展 API 真实放置；会话 `0d40afa7-...`、projectId `eae23a9b...`）。

---

## 5. §5 ⑤ HITL 真实回写 round-trip（两轮，均经用户明确批准）

| 轮次 | 批准文件 | 实测结果 |
|---|---|---|
| 注释级通道验证 | `local_wiring/approval.json` | 未批准变更被 `RealWriteError` 拒绝；批准后 `dry_run=False`、`WriteResult(ok=True, dry_run=False)`；三指令真实执行、注释落盘 `.esch2`、官方 `format validate` `error=0`、重解析计数一致 |
| 器件级业务改动 | `local_wiring/approval_e2e.json` | 4 次真实 `SCH_SourcePrimitiveComponent.update` + 2 个等待屏障；编辑器 API 与磁盘 `.esch2` 均确认 R1/R2 `LCSC=C2906982`、`Value=10k`、R1 `ReviewNote`；reader 重解析计数 3/3/6 一致；官方 `format validate` `.esch2` `error=0`、`warning=1`，`.epcb2` `error=0`/`warning=0`；同一工程端到端 RI 54.0→77.0（S=14.0） |

证据：`local_wiring/reports/component_roundtrip.json`、`e2e_with_diagnostics.json`。

---

## 6. 云端源码变更清单（仅一处文件）

**唯一变更文件**：`chiprevive_cloud/src/lcsc.py`（改前备份 `%TEMP%\lcsc_pre_contract_patch.py`）。其余云端业务代码、测试与文档零改动。

线上立创 MCP 与云端原代码的 3 处契约差异及修补：

1. **工具校准误命中**：原 `search_keywords=('search','product')` 会选中 `search_channel_products` 而非 `search_components`。修补：`LEGACY_SEARCH_ALIASES` 加入 `search_components`、`LEGACY_ALT_ALIASES` 加入 `find_alternatives`，精确别名优先于关键词匹配（不破坏 C6/C7 无 `names[0]` 兜底原则）。
2. **替代料参数不符**：线上 `find_alternatives` 必填 `product_code`（C 开头商品编号）且禁止 `keyword`，原代码传 `keyword` 导致 `ArgumentValidationError` 被治理拦截。修补：`check_part` 仅在精确型号无货且拿到 C 开头编号时以 `{'product_code': code, 'limit': 5}` 调用；搜索调用传 `{'keyword': part_number, 'page_size': 5}`。
3. **响应结构与中文编码**：线上返回 `result.searchResult.productRecordList[].productVO.stockStatus`，且服务端把 GBK 中文以 latin1 字节回传（如「充足」变成 `³ä×ã`），原 `_status_from_product` 读不到 `stock` 字段。修补：新增 `_decode_status` / `_norm` / `_products` / `_classify`，保留 `_status_from_product` 扁平结构兼容，按严格口径判定（精确料号/型号+现货=`instock`；模糊命中+现货或精确型号有替代=`alt`；证据不足=`unknown`，不臆断 EOL，符合 C8），保留 `Diagnostics` 非静默记录（C9）。

**回归验证（补丁后）**
- 离线契约桩 `local_wiring/verify_patched_lcsc.py`：**14/14 PASS**（校准、参数、GBK 解码、严格口径、不臆断 EOL、`LCSC_PART_QUERY_FAILED` / `LCSC_GOVERNANCE_REJECTED`、无 token 降级）。
- 全量基线：**119/119 通过**、变异 **10/10 KILLED**、无 `__pycache__`/`.git`/`_backup`、源码与报告无密钥泄漏。

**请云端注意**：由于该补丁，本机的 `chiprevive_cloud/` 与原始 zip（SHA256 `9ab78da…`）已产生分叉；若需回传或重新分发，请以本机目录重新打包并刷新 SHA256 与验收报告。

---

## 7. 实测发现与已知边界（诚实口径）

1. **`orchestrator.py` 不自动查料**：`run_pipeline(path, supply=None)` 的 `supply` 是注入参数，属原设计边界。直连可用路径为 `supply = LCSCSupply().build_supply_map(ir)` → `run_pipeline(path, supply=supply)`，现已无需任何本机适配层。若希望单条命令自动查料，需云端决定是否新增 CLI 入口。
2. **诊断未入原生报告**：`orchestrator.run_pipeline` 的 JSON 报告仍无 `diagnostics` 字段；事件挂在 `ir.diagnostics`，本机用 `local_wiring/report_with_diagnostics.py` 附加到报告 JSON（实测捕获编辑器生成工程索引的 `EPRJ3_BAD_INDEX_VERSION`）。
3. **编辑器工程索引格式差异**：lceda-pro 新建的工程索引为格式化 JSON（非行式 `||` 日志），ChipRevive 会记一条 `EPRJ3_BAD_INDEX_VERSION` 诊断；不影响解析与评分，但属真实编辑器工程与云端行式索引的兼容差异。
4. **画布 API 超时**：本会话 `eda.dmt_EditorControl.openDocument` 连续 60s 超时，PCB 画布放置器件未走通；改用 Source API 后原理图读写稳定，故器件级回写验证走的是原理图真实器件属性通道。
5. **确定性边界**：接真实 LLM 后不再逐字节一致；`wishful` 的 1 critical 为样例板工程缺陷（`SIM-01` 2.0A 超过 1.45A 载流，一阶闭式估算），未修改输入样例。
6. **红线遵守**：未自动下单或付费、未把 Fallback/DryRun 冒充真实能力、未把目标值写成已实测、未直接编辑 `.eprj3` 文件、未硬编码密钥、所有真实写入均经用户 HITL 批准。

---

## 8. 本机产出文件索引

| 路径 | 用途 |
|---|---|
| `chiprevive_cloud/src/lcsc.py` | 唯一并入线上 MCP 契约补丁的云端源码 |
| `local_wiring/lcsc_oauth_direct.py` | 本地 OAuth 2.0 + PKCE 授权与 token 注入（支持 `--refresh`） |
| `local_wiring/direct_lcsc_adapter.py` | 补丁前的本机适配层（已被原生补丁取代，留作对照） |
| `local_wiring/verify_direct_mcp.py` | 直连链路诊断脚本（记录原契约差异） |
| `local_wiring/verify_patched_lcsc.py` | 补丁后离线契约回归（14/14 PASS） |
| `local_wiring/supply_inject.py` | 方案 A 连接器查料注入脚本 |
| `local_wiring/lceda_runner.py` / `roundtrip.py` | 注释级回写适配层与人审门控验证 |
| `local_wiring/lceda_component_runner.py` / `roundtrip_component.py` | 器件级回写适配层与人审门控验证 |
| `local_wiring/report_with_diagnostics.py` | 将 `ir.diagnostics` 附加到端到端报告 |
| `local_wiring/reports/*.json` | 全部实测证据与逐器件查料依据（无密钥） |

---

## 9. 指挥单 001 执行结果与 v1.1 回传（2026-12-29 补齐）

本机 `chiprevive_cloud/` 已按指挥单 001 升级为 v1.1 活代码主线，A–D 全部闭环。第 7 节所记「`orchestrator.py` 不自动查料」「诊断未入原生报告」两项边界已由 B1/B2 解决；当前有效边界以 `chiprevive_cloud/docs/known_boundaries.md`（边界 1–6）为准。

| 任务 | 结果 | 关键证据 |
|---|---|---|
| A 线上 MCP 契约补丁并入与回归 | 完成 | `src/lcsc.py` 三处契约修补；14/14 离线契约桩、真实直连 pic 62/63（RI 55.2→78.2）、demo 3/3（RI 61.0→84.0） |
| B1 自动查料 CLI | 完成 | `src/orchestrator.py --auto-supply`、`run_auto_supply_pipeline`；`supply=None` 语义不变；无凭证降级记 `LCSC_SUPPLY_UNAVAILABLE` |
| B2 报告 diagnostics 与测试扩编 | 完成 | `run_pipeline` 返回 `diagnostics`；`tests/test_lcsc_contract.py` 14 项、`tests/test_v11.py` 10 项；`reports/pic_programmer_report.json` 同步更新（RI 38.0→61.0 不变） |
| C 新会话 PCB 画布重试 | 完成（如实记为边界） | `reports/pcb_canvas_retry_log.json`；`.epcb2` 保存产物官方 `format validate` 3 errors，已复位为 3 器件/3 网络/6 焊盘、error=0；可用真实回写通道为原理图 Source API |
| D 最终质量护栏 | 完成 | 凭证隔离口径下 9 套件 143/143、连续两次逐字节一致；变异 10/10 KILLED；Node 2 夹具 ok=true；零第三方依赖、无密钥落盘、工作树干净 |

**D 阶段新发现（边界 6）**：本机注入真实 `LLM_API_KEY` 与 `LCSC_MCP_TOKEN` 后，直接跑离线套件会触达真实服务并导致 `run_tests.py` 收到 DeepSeek HTTP 500、`test_lcsc_contract.py` C14 桩失败（13/14）；离线验收须在子进程清除凭证后执行，完整口径见 `docs/known_boundaries.md` 与 `docs/runbook.md` §7。

**v1.1 回传包**：`chiprevive_cloud_v1.1_20261228.zip`，136 条目、458,697 字节，SHA256 `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22`（顶层目录 `chiprevive_cloud/`，与 v1.0 基线包结构一致）。

**回令文档**：`chiprevive_return_report_001.md`（六小节，可直接贴回云端会话）。

**红线**：全程未自动下单/付费、未硬编码凭证、未把 Mock/DryRun/Fallback 冒充真实、未把目标值写成已实测、所有真实写入均经用户 HITL 批准。

---

## 10. 指挥单 002 执行结果与 v1.2 满级回升回传（2026-12-29）

本机 `chiprevive_cloud/` 已按指挥单 002 升级为 **v1.2**，并同步安装到桌面 `D:\ChipRevive`（GUI 已重启并加载新代码）。P0 11 项、P1 15 项、P2 5 项（D1–D31）全部完成，类别甲 J1–J5 已真 API 复核。

| 关键能力 | v1.1 | v1.2 实测 |
|---|---|---|
| 真实查料进评分（D1） | S 恒 0（键契约错位） | 统一 `supply_by_ref`，ref/lcsc 双键同分（全现货 S=35.0，一停产 17.5） |
| 文档正文落盘（D2） | 正文被丢弃，D 维只看布尔位 | 真实 DeepSeek 正文 + 事实自检 + 人审落盘 4 文件，D 满分 25 |
| 独立红蓝审查（D9/D10） | 橡皮章 + 红蓝同实例 | 结构化裁决、独立角色实例，桌面真跑拒绝 4 条不合格提案 |
| 治理与幂等（D11/D24） | 拒批仍写、重复提交 | 拒批写 0 条并记诊断；幂等键去重 |
| M 维区分力（D13/D14/D15） | `demo` 缺类归一化拿 25 满分 | 固定分母 + coverage；`pic` 间距 2→157 处实测，`demo` M=18.0（coverage=0.72） |
| 仿真依据（D17） | 默认 0.5mm/2A 臆造 critical | 追到实测网络 `/pic_sockets/VCC_PIC` 0.35mm，`assumed=False` |
| 供应链诚实口径（D6） | 用器件值模糊查料，S 虚高 | 只认真实料号；`pic` 63 条 `UNRESOLVED_NO_PARTNO`，S 不可评（边界 7） |

**验证数字**：10 套件 **214/214**（既有 143 + 新增 `test_v12.py` 71）、连续两次逐字节一致；变异 **10/10 KILLED**；Node `validate-source.js` 2 夹具 `ok=true`、`error=0`；零第三方依赖、无密钥落盘、工作树干净。桌面真 API 实测 `pic` RI 38.0→63.0（D25/S0/ M25/C13），4 个真文档落盘，诊断 78 条。

**口径变更**：7 处既有断言同步（P9、P2、A12、T2、A6、C10–C13、V3/V4/V5/V7/V8），逐条原断言/新断言/理由见 `CHANGELOG.md` §4 与 `chiprevive_return_report_002.md` ②。

**v1.2 回传包**：`chiprevive_cloud_v1.2_20261229.zip`，140 条目、496,498 字节，SHA256 `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f`（顶层目录 `chiprevive_cloud/`）。

**回令文档**：`chiprevive_return_report_002.md`（六小节，可直接贴回云端会话）。

**桌面安装版**：`D:\ChipRevive\ChipRevive.exe`（双击启动），已按 v1.2 重启；真 API 报告见 `D:\ChipRevive\data\reports\20261229_185523_pic_programmer.json` 与同名 `.md`，落盘文档见 `D:\ChipRevive\data\reports\20261229_185456_pic_programmer_docs\`。

## 11. 指挥单 003 高优先两项与 v1.3 回传（2026-12-30）

**003-高1（专家层可执行结构化几何提案）**：新增 `src/geometry.py` 共用契约；`LayoutExpert` 对实测低于 IPC-2221 阈值的电源网络产出 `payload`/`dimension='M'`/`dry_run=False` 提案；`MultiAgentOrchestrator` 经独立 Critic + `geometry_validator` + HITL 批准后真实写内存 BoardIR 并同步 M 维线宽样本，trace 记真实前后 RI，默认 `AutoDeny` 不变；CLI 增 `--approve-geometry`（仅批准内存 IR，不物化 `.eprj3`）。判定用例实测 RI 33.0→40.0（+7.0）。

**003-高2（真实立创编号 sidecar）**：`scripts/build_pic_partno_map.py` 用真实立创 MCP 按「型号/参数 + THT 封装 + 现货」三项核对，38/63 条写入 `data/samples/pic_programmer.lcsc_map.json`，25 条含糊/无现货如实留空（边界 8）；`src/partno.py` 注入 `Component.lcsc/mpn`，S 维按真实现货率 21.1 = 35×38/63 计分。同步修复 `src/lcsc.py::_products` 兼容线上 `result.searchResult.items` 字段（第 4 处契约补丁），真查料 `C410695`/`C111887`/`C3058`/`C663569` 全部 `instock`。

**验证数字**：11 套件 **239/239**（既有 214 + `test_v13.py` 25，0 处既有断言改动）、连续两次逐字节一致；变异 **10/10 KILLED**；Node 2 夹具 `0 error, 0 warning`；卫生扫描 0 命中。桌面真 API 端到端（17:39–17:40，86s）：`real_api={'llm': True, 'lcsc': True}`，38 条真实料号逐件实时查料全部 `instock`，25 条 `UNRESOLVED_NO_PARTNO`，4 个真文档落盘，RI **59.1→84.1（可直接复刻）**，S=21.1 不虚增；报告 `D:\ChipRevive\data\reports\20261230_174057_pic_programmer.json/.md`。

**v1.3 回传包**：`chiprevive_cloud_v1.3_20261230.zip`，149 条目、562,983 字节，SHA256 `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6`（顶层目录 `chiprevive_cloud/`）。

**回令文档**：`chiprevive_return_report_003.md`（六小节，可直接贴回云端会话）。

## 12. 指挥单 004 未完成任务收口与 v1.4 回传（2026-12-30）

**004-1（S 维口径与显式审批）**：安装孔/焊盘跳线/基准点/丝印 7 个 PCB 结构件从 S 维分母排除并披露；真 MCP 精确补入 J1 `C77831`，sidecar 39/63，S=24.4=35×39/56。新增 `<stem>.lcsc_approval.json` 显式审批契约（缺 `approved_by`/`reason`/现货一律拒绝并记诊断）、`scripts/build_partno_review.py` 与 `scripts/apply_partno_approval.py`，生成 8 组真 MCP 现货候选 + 2 组需明确型号/容量的审批清单，**默认不批准任何型号/封装变更**。

**004-2（能力快照只读基线）**：真实抓取 JLCPCB 能力页（原文「Min. track width and spacing (1 oz) 0.10 / 0.10 mm」），生成带 source/version/fetched_at/sha256/source_excerpt/update_policy/derivation 的只读快照，运行时 `default_profile()` 校验 sha256 后加载，篡改回退内置；阈值与内置一致，评分数值不变。

**004-3（D30 扩展）**：`solver` 新增 IPC-2152 1oz/2oz × 外层/内层 × 1-2L/4L+ 矩阵、反解线宽与叠层联动单端/差分阻抗（2 层微带、4+ 层带状线，标 `assumed`），专家层在 `metrics` 输出并对照工艺 profile 做可制造性校核。

**004-4（指挥端四组显式批准，S 维满级）**：指挥端明确批准 A BAT43 DO-35→SOD-123（`C19167`）、B BC237→BC337（`C328602`）与 BC307→BC327（`C47089394`）、C U1/U5/U6 具体型号（`C2688460`/`C646934`/`C9785`）、D RV1/P1/C4/D10（`C48997938`/`C474881`/`C249157`/`C19167`）；`scripts/apply_partno_approval.py` 生成 17 条带 `approved_by + reason` 的 `data/samples/pic_programmer.lcsc_approval.json`，2 条 `--override` 经真 MCP 按编号核对现货；sidecar 39 + 审批 17 = **56/56 BOM 采购件全现货，S=35.0（满级）**；`--clear` 可随时撤销回退 24.4。

**验证数字**：12 套件 **264/264**（新增 `test_v14.py` 25 项含两态可复现，显式口径变更 3 处）、连续两次逐字节一致；变异 **10/10 KILLED**；Node 2 夹具 `0 error/0 warning`；卫生扫描 0 命中。桌面真 API（18:05:45–18:07:17，98s）：`real_api={'llm': True, 'lcsc': True}`，**56/56 真实料号逐件实时 `instock`**，`UNRESOLVED_NO_PARTNO` 0 条，4 文档落盘，RI **73.0→98.0（可直接复刻）**，S=**35.0**；报告 `D:\ChipRevive\data\reports\20261230_180717_pic_programmer.json/.md`。

**v1.4 回传包（最终版）**：`chiprevive_cloud_v1.4_20261230.zip`，156 条目、586,575 字节，SHA256 `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2`；回令 `chiprevive_return_report_004.md`（六小节，SHA256 `ef5e87cb…957d57`）。汇总包刷新为 186 条目、2,698,229 字节，SHA256 `62eec885…27c1350`。

**剩余（仅外部挂起）**：飞书共享箱自动上传需组织管理员放开数据安全 scope，本机侧不重复尝试；云端可读交付以本地 md/zip 附件为准。

## 13. 指挥单 005：能力快照只读基线与 D30 完整落地（2026-12-30）

**能力快照只读基线**：真实抓取 JLCPCB 能力页 1oz/2oz × 1-2L/4L+ 四组原文（0.10/0.10、0.09/0.09、0.16/0.16、0.15/0.15 mm），写入 `source_exact` 与逐档 `source_excerpt`/`derivation='page_exact'`；`sha256` 改为覆盖除自身外全部快照内容；`load_snapshot` 全文件哈希 + 结构校验，6 类篡改/损坏一律回退内置；`select_profile` 双维度精确匹配，修复 `select_profile(4,'2oz')` 错选 `2oz_1-2L`；主线与桌面报告新增 `capability_snapshot` 披露生效基线（`integrity='sha256_verified'`）。默认档 0.10/0.10 与 `pic_programmer` 真 API 评分数值不变；另三档按原文校正并显式记入 CHANGELOG v1.5。

**D30 完整落地**：新增 `ipc2152_full_matrix()` 8 组（1oz/2oz × 外层/内层 × 1-2L/4L+）；新增 `solve_stackup_constraints()` 将反解线宽与叠层单端/差分阻抗联立，输出可行线宽或如实报冲突，全标 `assumed`；`StackupImpedanceExpert.metrics` 输出 `ipc2152_full_matrix`、`stackup_co_design`、`stackup_manufacturability`（含 `page_exact_limit`/`page_exact_ok`/`snapshot_sha256`），不满足原文极限记 `D30-01`。

**验证数字**：13 套件 **284/284**（新增 `test_v15.py` 20 项，0 处既有断言改动）、连续两次逐字节一致；变异 10/10 KILLED；Node 2 夹具 `0 error/0 warning`；卫生扫描 0 命中。桌面真 API（18:17:31–18:18:21，98s）：`real_api={'llm': True, 'lcsc': True}`，56/56 实时 `instock`，4 文档落盘，RI **73.0→98.0（可直接复刻）**，S=35.0，M=25.0；报告 `D:\ChipRevive\data\reports\20261230_181821_pic_programmer.json/.md`。

**v1.5 回传包**：`chiprevive_cloud_v1.5_20261230.zip`，157 条目、595,377 字节，SHA256 `39fb3275c5c42235e99b4a9c7f12195ae5cd373053b737a2dd318bacd4d8134a`；快照 SHA256 `5405c818c97614aac971a002761d3c9095368fec561868629f707790f3109bea`；回令 `chiprevive_return_report_005.md`（SHA256 `4e48dd46…15cf`）。汇总包刷新为 189 条目（含 v1.1–v1.5 全部回令与工程包，以同目录压缩包实际校验和为准）。

**剩余（仅外部挂起）**：飞书组织授权仍待管理员放开数据安全 scope；D30 一阶模型升级为认证结论需场求解器或板厂阻抗条实测数据。
