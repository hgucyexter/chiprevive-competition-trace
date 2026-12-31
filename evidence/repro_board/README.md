# 真复刻实测：用芯活（ChipRevive）在嘉立创EDA 里重造一块板（v1.7，2026-12-31）

> 一句话：`demo_sensor.eprj3`（3 器件 / 3 网络 / 6 引脚，无料号、无文档、未布线）→ 一条命令
> `python scripts/repro_board.py --source data/samples/demo_sensor.eprj3 --spec data/samples/demo_sensor.repro.json --name "ChipRevive 复刻板"`
> → 在嘉立创EDA（lceda-pro V4.1.140）新建工程、从系统库按**真实立创料号**放器件、画导线、
> 导入 PCB、板框 20×15 mm、自动布局 3/3、自动布线 3/3、保存；**网表逐引脚 100% 等价、DRC 严格模式 0 违规、
> 官方 `format validate` SCH 0 error / PCB 0 error**；复刻工程归档在本目录 `ChipRevive 复刻板.eprj3/`。

## 1. 复刻对象与零件

源工程 `cloud/data/samples/demo_sensor.eprj3`（嘉立创EDA 原生格式，3 个器件全是通用占位描述）：

| 位号 | 源值 | 源封装 | 复刻选用（系统库真实料号，`lib_Device.getByLcscIds` 解析） |
|---|---|---|---|
| R1 | `10k` | R0603 | `C25804` · UNI-ROYAL `0603WAF1002T5E` · 10kΩ ±1% 100mW 0603 |
| R2 | `10k` | R0603 | `C25804` · 同上 |
| J1 | `HDR2` | 2 脚插件 | `C124375` · `HDR-M_2.54_1x2P` · 1×2P 2.54 mm 排针 |

原网表（由 ChipRevive `readers.read()` 从源工程读取）：`VCC={R1.1,J1.1}`、`SIG={R1.2,R2.1}`、`GND={R2.2,J1.2}`。

> 说明：料号是**按值/封装选定的真实可购器件**并由规格文件 `cloud/data/samples/demo_sensor.repro.json` 显式登记（含理由），
> 不是从源工程里猜出来；选型发生在复刻阶段而不是源工程里。

## 2. 实测结果（`repro_report.json` 摘要，全部可由脚本重跑复现）

| 阶段 | 实测 |
|---|---|
| 读源工程 | 3 器件、6 个有网的引脚、3 网络 |
| 新建工程（`dmt_Project.createProject`） | `ChipRevive 复刻板.eprj3`（lceda-pro projects 根目录下） |
| 器件放置（`sch_SourcePrimitiveComponent.add`） | R1/R2 → `C25804`（0603WAF1002T5E）、J1 → `C124375`（HDR-M_2.54_1x2P），3/3 OK |
| 导线（`sch_SourcePrimitiveWire.add`，带网络名） | `VCC`、`SIG`、`GND`，3/3 OK |
| 编辑器网表 vs 源工程网表（逐引脚，`repro.netlist_diff`） | 3/3 器件、6/6 引脚、3/3 网络，差异 **0** → **等价** |
| 原理图→PCB（`pcb_Document.importChanges(force=true)`） | PCB 器件 3 个（导入时自动开启 `LeadShapeLayer`） |
| 板框（`pcb_PrimitivePolyline.create`，层 11） | 800×600 mil（20.32×15.24 mm） |
| 自动布局（`pcb_Document.autoLayout()`） | 3/3 成功 |
| 自动布线（`pcb_Document.autoRouting({layers:[1,2], optimization: COMPLETION})`） | 3/3 网络成功，5 段走线（SIG 10 mil、VCC 20 mil×2、GND 10 mil×2） |
| DRC（`pcb_Drc.check(true,false,false)`，严格模式） | **passed，0 违规** |
| schema 归一化（`repro.normalize_generated_source`） | 见 §3 |
| 官方 `format validate`（归一化后） | 原理图 **0 error**（1 warning: SCH_PAGE 缺 CANVAS，与既有工程一致）；PCB **0 error / 0 warning** |
| **重开工程复核** | 网表仍等价、PCB 器件 3、走线 5 段、DRC 仍 passed 0 违规 |

**结论：`REPRO_OK`。**

## 3. 过程中发现并修掉的 3 个真实缺陷（不是评测口径，是工具链/读取器的）

1. **读取器层数误算（已修 `src/readers/eprj3_reader.py`）**：lceda-pro 模板在 PCB 源里写出 32 个 `layerType=SIGNAL, use=false` 的 Inner 占位层，
   旧 `_count_copper_layers` 只按 `layerType` 计数，把 2 层板读成 **34 层**（会连带把 C 维多扣 2 分）。现只统计 `use!=false` 的铜层 → 2 层；`tests/test_v17.py` V17-3 覆盖。
2. **编辑器保存产物不符官方校验器 schema（`repro.normalize_generated_source` 归一化）**：V4.1.140 存盘的记录缺少官方 `format validate` 要求的若干必填字段
   （`ATTR.bold/italic`、`PAD.display/padLen`、`PAD_NET.padLen`、`PRIMITIVE.display`、`PREFERENCE.preferenceConfig`），
   直接校验会报 10+ 条 `SCHEMA_REQUIRED`。归一化只补缺失键、不改已有值，幂等；补齐后官方校验 0 error。原始保存产物保留为 `*.raw_editor_saved` 可逐字节对比。
3. **保存产物最后一条记录缺终止符 `|`（同上归一化修复）**：PCB 文件末尾的 GND 走线记录没有行结束符 `|`，读取端会丢掉整条记录 →
   重开后只剩 4 段走线、DRC 报 2 处 `No Connection`。归一化补 `|` 后重开 5 段走线、DRC passed。报告 `schema_fix` 字段有逐项计数。

## 4. 如实披露的边界

- **重开工程后 PCB 画布渲染异常**：本机 lceda-pro V4.1.140 在"关闭→归一化→重开"后，PCB 的**数据与校验都正常**
  （API 可读到 3 器件/5 走线/1 板框；网表等价；DRC passed；`format validate` 0 error），但画布不显示图元
  （`pcb_Document.getPrimitivesInRegion` 返回空；重新缩放也无效）。同一工程在**同一次会话内**（导入/布线/保存后）是正常渲染的
  （见 `03_pcb_rendered_earlier_run.png`，更早一次同规格复刻的会话内实拍：板框、R1/R2/J1 焊盘与顶层走线）。
  该现象**不是**归一化造成的（用未归一化的 `raw_editor_saved` 副本重开同样不显示）。
  我们**不把它藏起来**：复刻数据、网表、DRC、官方校验四项独立证据均通过；"重开后画布渲染"属编辑器本版本未解决问题，需要官方侧排查。
- **覆盖面**：当前真复刻只跑通**小型单页板**（`demo_sensor`，3 器件/3 网络）。63 器件的 `pic_programmer` 仍走评估/文档/查料/审批，不做全自动重建；
  布局/布线用的是 lceda-pro 内置自动引擎（`autoLayout`/`autoRouting`），不是 ChipRevive 自研布线器。
- **架构**：原理图为 ChipRevive 生成的规格（`demo_sensor.repro.json`：位置/连线/网络名），不是从旧 PCB 反推的布局。
  本目录的 `ChipRevive 复刻板.eprj3` 是 lceda-pro 工程（`.eprj3` 文件夹），未生成 Gerber；下单前仍需在编辑器中导出制造文件。

## 5. 复现命令

```bash
cd cloud
# 需要本机 lceda-pro（--lceda 或默认 C:\Program Files\lceda-pro\lceda-pro.exe）
python scripts/repro_board.py \
  --source data/samples/demo_sensor.eprj3 \
  --spec   data/samples/demo_sensor.repro.json \
  --name   "ChipRevive 复刻板" \
  --report out/repro_report.json \
  --snapshot out/shots
# 预期末尾：结果：REPRO_OK（网表 100% 等价，DRC passed）
```

离线复核（无需 lceda-pro）：`python tests/test_v17.py`（8 项，含归档产物读回与网表等价）。

## 6. 目录内容

| 文件 | 说明 |
|---|---|
| `ChipRevive 复刻板.eprj3/` | 本次复刻生成的嘉立创EDA 工程（含 `*.raw_editor_saved` 编辑器原始保存产物） |
| `repro_report.json` | 全流程实测报告（器件/料号、网表差异、PCB、DRC、校验、schema 修复计数） |
| `01_schematic.png` | 运行中实拍：复刻原理图（Sheet 上 3 器件 + VCC/SIG/GND 导线） |
| `03_pcb_rendered_earlier_run.png` | 同流水线更早一次复刻（`ChipRevive Repro Demo`）会话内渲染实拍：板框 + 器件 + 顶层走线 |
