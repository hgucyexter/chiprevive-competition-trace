# ChipRevive（芯活）架构与接口契约

> 版本：v1.1（2026-12-28） · 状态：M1–M7 已整合（真实回写就绪/MCP 治理/多 Agent/工艺能力/可观测性，全量 119 测试全绿）
> 适用范围：本文件是后续并行开发的**唯一接口契约**。各并行端只依赖本文件声明的
> 公共签名与数据模型，不依赖未声明的内部实现；签名变更须先改本文件并跑回归。

---

## 1. 设计原则（不可违背）

1. **确定性优先**：解析、评分、几何、求解全部为纯函数/纯计算，同输入必同输出，
   不依赖网络、时间、随机数或 LLM。LLM 只允许出现在"自然语言生成/方案草拟"层，
   且其输出必须经 Critic 与 HITL 把关，绝不进入解析与评分链路。
2. **反假绿**：测试断言真实可观测结果（计数、坐标、分数、异常类型），禁止把
   Mock/Fallback 的输出冒充真实能力；占位实现必须显式抛错或返回 `status=placeholder`。
3. **环境边界**：云端无本地编辑器/CLI，**电路类变更一律 DryRun（只登记不改板）**；
   文档类变更可在 IR 层真实生效。真实回写是本地端模块，经同一 Writer 接口注入。
4. **不硬编码、不编造**：解析器只读文件内容，不内置具体工程的器件/网络数字；
   任何对外事实（论文、官方文档、扩展）须有可访问 URL，查无实据即删除或标注。
5. **零重依赖**：运行时仅 Python 3 标准库；参考校验器（Node）只用于离线交叉验证，
   不进入运行时依赖。

---

## 2. 分层架构与依赖方向

依赖只能自上而下，**禁止反向依赖与同层环依赖**：

```
┌─────────────────────────────────────────────────────────────┐
│ L5 入口/编排层  orchestrator（CLI）、multiagent（多 Agent 编排）、 │
│                 scripts/collect                                │
├─────────────────────────────────────────────────────────────┤
│ L4 能力层       repair（迭代提质/真实回滚/HITL）、experts（13 专家）、│
│                 docgen（文档逆向）、lcsc（供应链归一）、mcp_gov（治理）│
├─────────────────────────────────────────────────────────────┤
│ L3 评估/求解层  scoring（RI，M 维已实化）、solver（一阶电气闭式解）、  │
│                 process_capability（工艺规则/几何/M 评分）          │
├─────────────────────────────────────────────────────────────┤
│ L2 格式/回写层  eprj3（格式层）、writers（DryRun/RealCLI 真实回写）、 │
│                 readers（kicad_reader / eprj3_reader 工厂）    │
├─────────────────────────────────────────────────────────────┤
│ L1 数据模型层   board_ir（BoardIR + ManufacturingFeatures）     │
└─────────────────────────────────────────────────────────────┘
        横切：llm_client（LLM 抽象 + Fallback）、mcp_client（JSON-RPC）、
              observability（Diagnostics 诊断 + 集中工程默认）
```

- **BoardIR 是唯一通用语言**：所有 reader 输出 `BoardIR`，所有下游只消费 `BoardIR`。
- 横切的 `llm_client` / `mcp_client` 不允许被 L1 导入（保持核心确定性）；
  `mcp_gov`/`multiagent` 只在 L4/L5 被装配，不进入 L1/L3 纯计算。

---

## 3. 目录树（统一工程根）

工程根：`/home/user/artifacts/chiprevive_cloud/`

```
chiprevive_cloud/
├── README.md                     # 首页（实测真实/占位分表，R3）
├── HANDOFF.md                    # 交接说明
├── ARCHITECTURE.md               # 本文件（架构与接口契约）
├── SYSTEM_DESIGN.md              # 系统设计（来源已修正，D 表已对齐代码）
├── .gitignore
├── reference/
│   └── format_skill/             # 官方格式参考（easyeda-format-skill 离线副本）
│       ├── SKILL.md              # 行格式/最终一致性/校验流程权威依据
│       ├── validate-source.js    # Node 零依赖校验器（离线交叉验证用）
│       ├── prim/  schema/  examples/  documents_*.md
├── data/
│   ├── samples/pic_programmer.kicad_pcb   # 真实 KiCad 样本（63 器件/111 网络）
│   └── raw/sample_5.jsonl
├── scripts/collect.py
├── src/
│   ├── board_ir.py               # L1 数据模型
│   ├── readers/                  # L2 reader 工厂与实现
│   │   ├── __init__.py           # read(path) 工厂
│   │   ├── kicad_reader.py       # 真实 S 表达式解析器
│   │   └── eprj3_reader.py       # P0 真实解析器（原 NotImplementedError）
│   ├── eprj3/                    # L2 eprj3 格式层（确定性、零 LLM）
│   │   ├── __init__.py           # 公共 API
│   │   ├── errors.py             # Eprj3Error/Format/Project
│   │   ├── codec.py              # 行解析/裁决/分段
│   │   ├── geometry.py           # 单位换算/多边形/包围盒
│   │   ├── project.py            # 工程目录发现
│   │   └── model.py              # 格式级语义视图
│   ├── writers/                  # L2 回写器抽象 + DryRun/真实
│   │   ├── __init__.py           # get_default_writer/select_writer
│   │   ├── base.py               # BoardWriter/WriteResult
│   │   ├── dry_run.py            # DryRunWriter（云端默认）
│   │   └── real_writer.py        # M1 RealCLIWriter（守卫/审批/一致性等待）
│   ├── process_capability/       # M5 工艺能力库
│   │   ├── __init__.py
│   │   ├── rules.py              # ProcessProfile（纯数据，来源/版本）
│   │   ├── features.py           # ManufacturingFeaturesBuilder
│   │   └── m_score.py            # M 真实评分
│   ├── observability/            # M6 诊断 + 配置
│   │   ├── __init__.py
│   │   ├── diagnostics.py        # Diagnostics/DiagnosticEvent
│   │   └── config.py             # EngineeringDefaults/DEFAULTS
│   ├── mcp_gov/                  # M2 MCP 治理
│   │   ├── __init__.py
│   │   ├── hitl.py               # HITL 统一契约 hitl(subject)->bool
│   │   ├── validation.py         # 调用前参数校验
│   │   ├── circuit_breaker.py    # 熔断状态机（时钟可注入）
│   │   ├── governance.py         # 读写分类/写门控
│   │   ├── tokens.py             # TokenProvider
│   │   ├── calibration.py        # list_tools 校准（无 names[0] 兜底）
│   │   └── governed_client.py    # GovernedMCPClient
│   ├── multiagent/               # M3 多 Agent
│   │   ├── __init__.py
│   │   ├── planner.py            # DAG 规划
│   │   ├── router.py             # 步骤级模型路由
│   │   ├── critic.py             # 独立 Critic（强制不同模型）
│   │   ├── rollback.py           # 快照/真实恢复
│   │   ├── trace.py              # 步骤级 Trace
│   │   └── orchestrator.py       # MultiAgentOrchestrator
│   ├── scoring.py                # L3 RI 评估（M 维接入工艺库）
│   ├── solver.py                 # L3 一阶电气求解
│   ├── repair.py                 # L4 迭代提质（真实回滚，复用 writers）
│   ├── docgen.py                 # L4 文档逆向生成
│   ├── lcsc.py                   # L4 供应链状态归一（校准/诊断）
│   ├── orchestrator.py           # L5 端到端编排/CLI
│   ├── llm_client.py             # 横切：LLMClient + FallbackLLM
│   ├── mcp_client.py             # 横切：MCPClient（JSON-RPC over HTTP）
│   └── experts/                  # L4 专家库
│       ├── __init__.py           # build_registry/run_wishful/get
│       ├── base.py               # Expert 契约
│       ├── registry.py           # 注册表与 DAG 顺序
│       ├── review_experts.py     # safety/power/embedded/si_pi/ddr
│       ├── board_experts.py      # layout/stackup_imp/enclosure/simulation
│       └── transform_experts.py  # subsystem/reconfigure/narrowgen/datasheet
├── tests/
│   ├── run_tests.py              # 基线自检（14/14）
│   ├── test_eprj3.py             # eprj3 专项（48/48）
│   ├── test_observability.py     # M6（6/6）
│   ├── test_process_capability.py# M5（10/10）
│   ├── test_mcp_gov.py           # M2（18/18）
│   ├── test_multiagent.py        # M3（13/13）
│   ├── test_real_writer.py       # M1（10/10）
│   ├── run_all.py                # 全量入口（7 套件，119 用例）
│   ├── mutation_test.py          # 变异测试（10/10 KILLED）
│   └── fixtures/
│       ├── build_fixtures.py     # 确定性夹具生成器
│       ├── demo_sensor.eprj3/    # 官方校验 ok=true（3 器件/3 网络/6 焊盘）
│       └── consistency.eprj3/    # 最终一致性/删除（ok=true）
└── reports/                      # 样例运行产物（JSON）
```

> **工作树边界（2026-12-28 清理后）**：`_backup/`（原始 v2 zip + workbuddy 完整只读
> 快照）与 `.git/` 已移出交付工作树，工程外留存于
> `/home/user/artifacts/chiprevive_cloud_moved_out_20261228/{_backup,git}`；
> 完整可回滚整树备份为 `/home/user/artifacts/chiprevive_cloud_full_rollback_20261228.tar.gz`。
> 交付工作树只含当前干净的源码、测试、文档与参考，不含任何历史快照或版本控制目录。

---

## 4. L1 数据模型契约（`board_ir.py`）

全部为 `@dataclass`，字段名即契约，禁止在不升级本文件的情况下删改字段：

| 类型 | 关键字段 |
|---|---|
| `Pad` | `num:str, x:float, y:float, net:str=""` |
| `Component` | `ref:str, value:str="", footprint:str="", lcsc:str="", mount:str="unknown", x:float=0, y:float=0, pads:List[Pad]` |
| `Net` | `name:str, members:List[str]`（成员形如 `"U1.3"`） |
| `Stackup` | `layers:int=0, copper_weight:str=""` |
| `Documents` | `readme/bom/assembly/fab_files/test_doc: bool`（5 个布尔位） |
| `BoardOutline` | `width_mm:float=0, height_mm:float=0` |
| `ProjectInfo` | `name:str, format:str, version:str=""`（format ∈ `kicad`/`eprj3`） |
| `ManufacturingFeatures` | `trace_widths_mm/hole_diameters_mm/annular_rings_mm/clearances_mm: List[float]`；派生属性 `available/min_*/n_*/has_clearance` |
| `BoardIR` | `project, components:List[Component], nets:List[Net], stackup, documents, board, manufacturing:ManufacturingFeatures`；方法 `to_dict()` |

**约定**：所有坐标单位统一为 **毫米（mm）**；`mount` 封闭取值 `smt | tht | unknown`。
`manufacturing` 由 reader 从真实图元填充；无任何几何时 `available=False`，M 维显式判 0 而非满分占位。

---

## 5. L2 接口契约

### 5.1 reader 工厂（`readers/__init__.py`）

```python
def read(path) -> BoardIR:
    # 目录且以 .eprj3 结尾 -> eprj3_reader.read
    # 以 .kicad_pcb 结尾     -> kicad_reader.read
    # 其余 -> raise ValueError("暂不支持的工程格式: ...")
```

- `kicad_reader.read(path, diagnostics=None) -> BoardIR`：真实 S 表达式解析（tokenize/parse），并填充 `manufacturing` 几何；诊断实例挂在 `ir.diagnostics`。
- `eprj3_reader.read(path, diagnostics=None) -> BoardIR`：见 §5.3。坏记录进 `Diagnostics`，不静默跳过。

### 5.2 eprj3 格式层公共 API（`eprj3/__init__.py`）

```python
# 工程发现
discover(root: str) -> Eprj3Project
# 记录流解析
parse_text(text: str) -> ParsedSource
parse_file(path: str) -> ParsedSource
# 单条/流
parse_line(line: str, line_no: int) -> Optional[Record]
parse_stream(text: str) -> List[Record]
resolve_records(records, default_client="") -> Dict[str, Record]
split_documents(records) -> List[DocumentSegment]
# 几何/单位
mil_to_mm(v) -> float          # *0.0254
sch_unit_to_mm(v) -> float     # *0.254
polygon_points(path) -> List[Tuple[float, float]]
bbox_mm(path) -> Tuple[float, float]
# 语义视图
attr_map(segment, component_id) -> Dict[str, str]
footprint_hole_flags(segment) -> Optional[bool]   # True 通孔 / False 全贴 / None 无焊盘
parse_keyed_id(rec_id) -> list
# 异常
Eprj3Error, Eprj3FormatError(detail, line_no=0), Eprj3ProjectError
```

**核心数据结构**：
- `Record(type, id="", ticket=0, payload:Optional[dict]=None, line_no=0, client="")`，
  属性 `is_deleted_atom`（payload 为 None 且非 DOCHEAD）。
- `DocumentSegment(head, client, records, deleted)`，属性 `doc_type/uuid`，
  方法 `resolve() -> Dict[str, Record]`。
- `Eprj3Project(root, name, index_file, pcb_files, sch_files, config_files,
  var_files, panel_files, other_files)`，方法 `all_design_files()`。
- `ProjectFile(kind, path, name)`；`ParsedSource(path, segments)`，
  方法 `by_type(doc_type)/first_of_type(doc_type)/all_resolved()`。

**格式语义（实现必须遵守，依据官方 SKILL.md）**：
1. 行形式 `{"type","ticket","id"}||{内层}|`，`||` 分界，行尾 `|`+LF；
   容忍 CRLF、缺尾 `|`、缺 ticket/id。
2. 最终一致性：同 id 多行，**ticket 大者胜**；ticket 相同则 **client 字典序大者胜**；
   type 不参与比较。
3. 删除：空载荷（`...||`）删原子；`{"type":"DELETE_DOC"}||{"isDelete":true}`
   删整文档（false 可撤销）。
4. 单位：PCB 坐标 mil（1 mil=0.0254 mm）；原理图 0.01 inch（1 单位=0.254 mm）。

### 5.3 eprj3_reader（P0 已实现）

```python
def read(path, diagnostics=None) -> BoardIR:
    # discover -> 解析 .epcb2 -> 建封装索引 -> 提取 DfM 几何
    # 器件/焊盘/网络/板框/层叠 -> 组装 BoardIR（mil 统一换算 mm）
```

内部可复用函数（并行端可 import，但签名以本文件为准）：
`_build_footprint_index(pcb_sources, diagnostics)`、`_rotate(lx,ly,angle)`、
`_build_pads(seg,comp_id,cx,cy,angle,mirror,fp_info,diagnostics)`、
`_build_component(seg,comp_rec,fp_index,diagnostics)`、`_extract_outline(seg)`、
`_count_copper_layers(seg)`、`_index_version(project,diagnostics)`、
`_extract_manufacturing(pcb_sources, diagnostics)`。

**关键行为契约**：
- 焊盘绝对坐标 = 封装局部坐标（含镜像/旋转）+ 器件原点；缺封装几何时
  **回退器件原点，不臆造坐标**（num/net 仍准确）。
- 通孔判据：PAD `layerId==12` 或 `hole` 非空；据此推断 `mount`。
- 网络成员由 `PAD_NET` 键式 id 与 `padNet` 汇总；`NET` 声明纳入无连接网络。

### 5.4 Writer 契约（`writers/`）

```python
@dataclass
class WriteResult:
    ok: bool; target: str=""; operations: List[str]; dry_run: bool=True; error: str=""

class BoardWriter(ABC):
    name: str
    @abstractmethod
    def apply(self, change): ...                       # 返回该 change
    @abstractmethod
    def write_project(self, ir, target=None) -> WriteResult: ...

class DryRunWriter(BoardWriter): ...                  # 云端默认，只登记不落盘
def get_default_writer(target="") -> BoardWriter      # 返回 DryRunWriter
def select_writer(target="", runner=None) -> BoardWriter  # 按环境选择
```

真实回写器（M1，`real_writer.py`）**继承 `BoardWriter` 且保持两方法签名不变**：
- 云端守卫：未设 `CHIPREVIVE_ALLOW_REAL_WRITE=1` 时拒绝实例化，`select_writer` 默认返回 DryRun；
- 真实命令经 `ExtensionTransport`（`submit/wait_for_persist_ready/wait_for_all_docs_consistent`），
  `CLITransport` 用注入式 `runner`，未注入 runner 首次执行显式报错；
- 未批准（`approved=False`）不写；成功后 `dry_run=False`。通过 `RepairEngine(writer=...)` 注入。

---

## 6. L3 评估/求解契约

### 6.1 scoring（`scoring.py`，纯计算）

```python
@dataclass SubScore: name:str, score:float, weight:float, details:List[str]
@dataclass RIResult: ri:float, grade:str, sub:Dict[str,SubScore]; to_dict()

def evaluate(ir, supply:Optional[Dict[str,str]]=None) -> RIResult
def score_documents(ir)->SubScore          # D，维度上限 25，当前规则满 23
def score_supply(ir, supply=None)->SubScore  # S，权重 35；None 时标记待补
def score_complexity(ir)->SubScore         # C，权重 15
def score_manufacturing(ir, profile=None)->SubScore  # M，权重 25（接入工艺库真实评分）
```

- 四维权重 D25 + S35 + M25 + C15 = 100；`grade`：≥80 可直接复刻 / ≥50 需补全 / 其余暂不可复刻。
- `supply` 取值封闭 `instock | alt | eol | unknown`；S 公式
  \(S=35\,(n_{instock}+0.6\,n_{alt})/n_{total}\)（unknown 不计现货/替代，保守不得分）。
- M 维由 `process_capability` 按 `ProcessProfile` 对 reader 真实几何逐特征计数扣分；
  无几何（`available=False`）显式判 0 并注明无法评估。

### 6.2 solver（`solver.py`，闭式估算）

```python
current_capacity(width_mm, copper_um, rise_c=10, outer=True) -> float   # IPC-2221
temperature_rise(current_a, width_mm, copper_um, outer=True) -> float
required_width(current_a, copper_um, rise_c=10, outer=True) -> float
microstrip_impedance(width_mm, height_mm, dielectric, thickness_um=35) -> float
oz_to_um / um_to_mil / mm_to_mil / cross_section_mil2
```

---

## 7. L4 能力层契约

### 7.1 Expert 契约（`experts/base.py`）

```python
@dataclass Finding: severity, rule, message, evidence=""
@dataclass Proposal: action, target, basis, confidence=0.0,
                     requires_human=True, dry_run=True
@dataclass ExpertResult: expert, stage, findings[], proposals[],
                     metrics:dict, status="ok", note=""; to_dict(); n_critical

class Expert:
    name, stage, desc
    def analyze(self, ir, context:Optional[dict]=None) -> ExpertResult  # 抽象
```

注册表（`registry.py`）：`build_registry()`（幂等）、`get(name)`、`names()`、
`by_stage(stage)`、`ordered()`；DAG 阶段顺序
`design → simulate → layout → review → transform`。
入口 `run_wishful(ir, context=None) -> dict`。

**13 个专家（全部真实规则计算，无占位）**：
power/embedded/narrowgen（design）、simulation（simulate）、
layout/stackup_imp/enclosure（layout）、safety/si_pi/ddr（review）、
subsystem/reconfigure/datasheet（transform）。

### 7.2 repair（`repair.py`）

```python
@dataclass Change: round_no, dimension, action, basis, risk,
                   approved=False, dry_run=False
@dataclass RoundTrace: round_no, before_ri, after_ri, changes[], rolled_back=False
@dataclass RefinementResult: start_ri, final_ri, rounds[], pending_writer[],
                   converged; to_dict()

class RepairEngine:
    def __init__(self, gen_llm=None, critic_llm=None, writer=None,
                 hitl:Optional[Callable]=None)
    def refine(self, ir, max_rounds=5, target_ri=80) -> RefinementResult
```

- 文档类变更在 IR 层真实生效并重算 D 分；电路类经 `writer.apply` 登记到 `pending_writer`。
- 每轮先快照，`after < before` 时用 `multiagent.rollback` 真实恢复（非空操作）；无真实提分空间即收敛，不空转。
- 红蓝：未单独提供 critic 时显式标注 `critic_independent=False`；独立 Critic 经 `multiagent.Critic` 强制不同模型。
- 能力标记 `is_fallback`（LLMClient=False/FallbackLLM=True）替代类名字符串判定。
- HITL 回调签名 `hitl(subject) -> bool`（M2 与 M3 统一契约）。

### 7.3 docgen / lcsc

- `DocGenerator(llm=None).generate(ir) -> dict`（键：status/readme/bom_note/
  assembly/test_note）；无 LLM 时用规则从 IR 提取真实事实，输出标注"草稿，待人审"。
- `LCSCSupply(token=None, url=MCP_URL, diagnostics=None)`：`available()/check_part(part)->状态/
  build_supply_map(ir)->{ref:status}`；把 MCP 结果归一为 instock/alt/eol/unknown。
  工具名经 `mcp_gov.calibrate` 用 list_tools 校准（无 names[0] 兜底）；单器件失败进诊断，不静默跳过。

---

## 8. L5 编排与横切

- `orchestrator.run_pipeline(path, supply=None) -> dict`；
  `run_wishful_pipeline(path, context=None) -> dict`；CLI
  `python3 orchestrator.py <path> [--report f.json] [--wishful]`。
- 横切 `llm_client`：`LLMClient.chat(messages, temperature=0.2)`、
  `FallbackLLM`（确定性模板）、`get_llm()`（环境变量 LLM_* 配置，否则回退）。
- 横切 `mcp_client`：`MCPClient(url, token, protocol, timeout)`，
  `initialize/list_tools/call_tool`；兼容 JSON 与 SSE；token 缺失显式报错。

---

## 9. 测试契约（防假绿）

| 套件 | 命令 | 现状 | 断言内容 |
|---|---|---|---|
| 基线 | `python3 tests/run_tests.py` | 14/14 | 真实样本 63/111、文档提分、供应链分档、求解器、eprj3 真实解析、13 专家 |
| eprj3 专项 | `python3 tests/test_eprj3.py` | 48/48 | 正常 12 + 一致性 7 + 边界 13 + 异常 16 |
| M6 可观测 | `python3 tests/test_observability.py` | 6/6 | 诊断记录/计数/序列化、集中默认与 resolve |
| M5 工艺 | `python3 tests/test_process_capability.py` | 10/10 | profile/特征构建/无几何判 0/满分/违规扣分/注入 |
| M2 治理 | `python3 tests/test_mcp_gov.py` | 18/18 | 校验/熔断/门控/HITL/校准/Token |
| M3 多 Agent | `python3 tests/test_multiagent.py` | 13/13 | DAG/路由/Critic/回滚/Trace/编排 |
| M1 回写 | `python3 tests/test_real_writer.py` | 10/10 | 守卫/审批/一致性/选择器 |
| 全量入口 | `python3 tests/run_all.py` | 119/119 | 一次跑完 7 套件 |
| 变异测试 | `python3 tests/mutation_test.py` | 10/10 KILLED | 关键变异须被测试杀死（反假绿） |

**准入规则**：
1. 任何新增/修改公共签名，须同步补测试且全量 119 全绿方可合并。
2. 异常用例必须断言具体异常类型，不允许裸 `except` 兜底通过。
3. 夹具生成器 `build_fixtures.py` 须确定性可复现，且夹具通过官方
   `validate-source.js`（`ok=true`），禁止手写未经校验的"样本"。
4. 关键逻辑变更须经变异测试确认对应变异仍被 KILLED。

---

## 10. 契约变更流程

1. 先改本文件对应签名/数据模型并注明版本与原因；
2. 改实现与测试，本地跑两套件全绿；
3. 在 git 提交信息中引用本文件章节；破坏性变更须保留一个版本的兼容再导出。
