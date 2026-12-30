# 已知边界（Known Boundaries）

版本：v1.1（2026-12-28）
说明：本文只陈述实测事实、触发条件与当前处理方式，不把受阻项包装成成功项。路径均为工程内相对路径。

---

## 边界 1：编辑器工程索引格式化 JSON 触发 `EPRJ3_BAD_INDEX_VERSION`

- **现象**：lceda-pro V4.1.140 新建的文件夹工程，其工程索引是格式化 JSON（非云端格式文档定义的行式 `||` 日志）；ChipRevive 解析时会记录一条 `EPRJ3_BAD_INDEX_VERSION` 诊断事件。不影响器件/网络/焊盘解析与评分。
- **触发条件**：读取由 lceda-pro 编辑器直接创建并保存的 `.eprj3` 文件夹工程；v1.1 起该事件可通过 `run_pipeline` 报告的 `diagnostics` 字段直接看到。
- **当前处理方式**：容错解析并显式记入 `Diagnostics`（不静默吞错）；不改动 reader 的行式索引契约。若需完全消除该诊断，需云端评估是否扩展索引解析格式。

## 边界 2：接入真实 LLM 后输出非逐字节一致

- **现象**：配置 `LLM_API_KEY` 等环境变量后，文档与提质方案由真实模型生成，同输入重复运行的输出随模型响应变化；离线无凭证的 `FallbackLLM` 模式下，重复运行仍逐字节一致（`cmp` 通过）。
- **触发条件**：`LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` 已注入，走 `LLMClient(is_fallback=False)`。
- **当前处理方式**：确定性验收一律在无凭证 `FallbackLLM` 模式下执行；真实 LLM 输出单独标注 `is_fallback=False` 与模型名，不与回退输出混列。报告 JSON 中密钥 0 命中。

## 边界 3：自动查料路径（B1）的能力范围与降级条件

- **现象**：`src/orchestrator.py --auto-supply` 单命令执行「解析 → 自动查料 → 流水线」。无 `LCSC_MCP_TOKEN` 时，`LCSCSupply().build_supply_map(ir)` 返回空映射，S 维按 0 计，报告 `diagnostics` 记 `LCSC_SUPPLY_UNAVAILABLE`，CLI 打印「降级」；不伪装成已查到现货。有凭证时按线上 `search_components` / `find_alternatives` 真实契约查料，严格口径判定（精确料号/型号+现货=`instock`；模糊命中+现货或精确型号有替代=`alt`；证据不足=`unknown`，不臆断 EOL），单器件失败记 `LCSC_PART_QUERY_FAILED` 进诊断。
- **触发条件**：`--auto-supply` 与 `--wishful` 互斥；无 token 或 MCP 不可用时进入降级分支。
- **当前处理方式**：默认流水线仍为 `supply=None` 手动注入语义；自动查料能力范围限于立创商城在售商品与替代料查询，不自动下单、不自动付费，查料结果需人审后用于工程决策。

## 边界 4：PCB 画布回写状态（本批新会话重试结论）

- **现象**：换用全新编辑器会话后，`dmt_EditorControl.openDocument` + `waitForDocumentReady` 在约 26s 内成功（旧会话 60s 超时未复现），`pcb_PrimitiveComponent.create` 成功放置器件（primitiveId `a815f2c0440404d6`）。但 `sch_SourceDocument.waitForPersistReady` 与 `sch_Document.waitForAllDocsConsistent` 通过后磁盘 `.epcb2` 未更新；必须显式 `activateDocument` + `pcb_Document.save()` 才落盘（11,408 → 32,880 字节）。保存后的产物与 ChipRevive 行式 codec 及官方校验器不兼容：同一 reader 解析为 4 器件/4 网络/8 焊盘（新增 1 个空值 R1），`format validate` 报 3 个 `SCHEMA_REQUIRED`（缺 `display`，涉及 `DRC`/`PROHIBITEDREGION`/`PARTITION` 记录）；删除探针后保存导致 `.epcb2` 第 62 行 `Eprj3FormatError: 缺少外壳/载荷分隔符 '||'`。
- **触发条件**：通过 `pcb_PrimitiveComponent` 在 PCB 画布增删器件并由 `pcb_Document.save()` 写回 `.epcb2`。
- **当前处理方式**：PCB 画布回写**未打通为可用通道**，已关闭会话并将测试工程 `.epcb2` 复位为原始夹具（复位后 reader 3/3/6、`format validate` error=0）。完整操作日志见 `reports/pcb_canvas_retry_log.json`。当前可用的真实回写通道是原理图 Source API（`SCH_SourcePrimitiveComponent.update` + `waitForPersistReady` / `waitForAllDocsConsistent`，详见 `docs/runbook.md` 与本机适配层）。建议云端评估是否适配编辑器 V4.1.140 的 `.epcb2` 输出格式。

## 边界 5：样例板 KiCad 解析诊断在 v1.1 报告中可见

- **现象**：`run_pipeline` 对 `data/samples/pic_programmer.kicad_pcb` 生成 2 条 `KICAD_BAD_NUMBER` 诊断（数值无法解析 `['clearance', 'outline']`，context=`clearance`）。v1.0 报告未序列化诊断，v1.1 起在 `diagnostics` 字段可见；RI 仍为 38.0 → 61.0，既有字段逐项不变。
- **触发条件**：解析含 `clearance`/`outline` 非数值字段的 KiCad 样例板。
- **当前处理方式**：容错解析并显式记录诊断；不修改输入样例，不把该诊断当作阻断错误。

## 边界 6：离线全量测试须在凭证隔离环境执行

- **现象**：本机已注入真实 `LLM_API_KEY` 与 `LCSC_MCP_TOKEN` 后，直接执行 `tests/run_all.py` 会失败：`run_tests.py` 有用例触达真实 DeepSeek 接口（实测返回 HTTP 500 `internal_error`），`test_lcsc_contract.py` 的 C14「无 token available=False」因真实 token 存在而失败（13/14）。这不是代码回归，而是离线桩与真实凭证环境冲突。
- **触发条件**：运行离线测试套件时 User/Process 环境变量中存在 `LLM_API_KEY`（或 `LLM_BASE_URL`/`LLM_MODEL`）或 `LCSC_MCP_TOKEN`/`LCSC_MCP_REFRESH_TOKEN`。
- **当前处理方式**：离线验收统一在子进程清除上述凭证后执行（`env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL -u LCSC_MCP_TOKEN -u LCSC_MCP_REFRESH_TOKEN PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py`），实测 9 套件 143/143 全绿、连续两次输出逐字节一致；不改用户环境变量、不修改 C14 桩以掩盖冲突。建议云端评估是否为 C14 增加环境变量显式隔离。

## 边界 7：无料号工程 S 维诚实不可评（v1.2 D6 口径修正）

- **现象**：v1.1 `build_supply_map` 以 `comp.lcsc or comp.value or comp.ref` 作查询键，对 `pic_programmer.kicad_pcb`（63 器件、0 个 LCSC 编号）用 `10uF`/`7805` 等器件值模糊搜索并把首条现货判为 `instock`，得到 62/63 映射与虚高 S 分。v1.2 按 D6 收紧为只认真实料号（`lcsc`/`mpn`），`pic` 返回空映射、63 条 `UNRESOLVED_NO_PARTNO` 诊断，S 明细写「63 器件无料号，S 不可评」。
- **触发条件**：工程器件未携带立创商城编号或明确 MPN。
- **当前处理方式**：禁止用器件值查料，不把别人家的同值商品判成本工程现货；这是修 bug 不是能力退步，v1.1 报告中基于器件值模糊查料的 S 分与 RI 数字自 v1.2 起失效。需要真实 S 分时，须在工程中补全真实立创编号，或由调用方按 `ref` 键显式注入已核对的 supply 映射（D1 统一访问器支持两种键形态）。

## 边界 8：样例真实料号 sidecar 的覆盖边界（v1.3 003-高2，v1.4 004-1 更新）

- **现象**：`pic_programmer.kicad_pcb` 为老式 THT 参考设计，63 个条目中 39 个经真实立创 MCP 严格核对（型号/参数 + THT 封装 + 现货，含 v1.4 补入的 J1 `C77831`）；另 7 个为 PCB 非采购件（P101–P106 安装孔 `MountingHole:MountingHole_4.3mm_M4`、JP1 焊盘跳线 `Jumper:SolderJumper-2`），不计入 BOM；剩余 17 个采购件无法在不臆造的前提下确定立创编号：含糊占位型号（`PIC_8_PINS`、`PIC_18_PINS`、`24Cxx`、`CONN_2`、`SCHOTTKY`、`0`、`RV1=1K`），或精确型号/封装无现货（`BAT43` DO-35 ×7 精确 C2969830/C6750501/C6750493 全无货，不以 SOD-123 贴片冒充；`BC237`/`BC307` TO-92）。
- **触发条件**：对无料号工程求值 S 维或执行 `run_project` / `run_pipeline` / `run_auto_supply_pipeline`。
- **当前处理方式**：`scripts/build_pic_partno_map.py` 输出 `data/samples/pic_programmer.lcsc_map.json`（39 条）与 `reports/pic_programmer_partno_evidence.json`；`src/partno.py` 注入 `Component.lcsc/mpn`，S 维按真实现货率 `35×39/56=24.4` 计分，不硬凑 35.0。v1.4 另生成 `docs/pic_programmer_partno_review.md` 列出 8 组真 MCP 候选与 2 组需明确型号/容量的待确认项；只有指挥端通过 `<stem>.lcsc_approval.json` 显式 `approved_by + reason` 批准后才注入，未批准一律保持无料号与 `unknown`。

## 边界 9：工艺能力 profile 与 D30 一阶模型边界（v1.5 005）

- 快照阈值严格对应 JLCPCB 能力页 2026-12-30 原文四档（1oz/2oz × 1-2L/4L+），
  `sha256` 保证本地只读完整性，但**不提供密码学签名**：若同时改写阈值与
  `sha256` 字段，等价于人工发布新快照；版本与哈希记入 CHANGELOG 供人工复核。
- 钻孔 0.20mm 为常规不加价机械钻孔门槛，0.10mm 属加价极限；PTH 环宽取
  原文绝对最小/推荐值，实际加价与拼版约束以板厂报价前 DFM 为准。
- D30 的 IPC-2152 内层/多层散热修正系数（0.80 / 0.90）与微带/带状线差分耦合
  系数（0.48 / 0.72）均为**一阶经验假设**（`assumed=True`），非场求解、非板厂
  认证；高速/大电流板须以场求解器与板厂阻抗条/热仿真复核。
