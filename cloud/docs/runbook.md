# ChipRevive 本机部署与接线 Runbook（M4）

> 面向 workbuddy：照着本文从零把工程跑起来、接上本机凭证、完成真实回写与下单。
> 云端交付包**不含任何真实凭证、不内置重依赖**；缺凭证时全链优雅降级、可离线复跑。

- 文档版本：2026-12-28
- 适用工程：`chiprevive_cloud/`（交付 zip 解压后的根目录）
- 确定性原则：同输入同输出，重复运行逐字节一致；任何"已实测"都有对应命令与计数。

---

## 1. 环境要求

| 组件 | 版本 | 用途 | 是否必需 |
|---|---|---|---|
| Python | 3.11+ | 核心评估/提质/全部离线测试 | 必需 |
| Node.js | 18+ | 官方 `validate-source.js` 格式校验 | 仅格式校验时需要 |
| 第三方 Python 包 | 无 | 核心零第三方依赖，标准库即可 | — |
| 立创EDA 专业版（lceda-pro） | 本机已安装并登录 | 真实回写/下单 | 仅真实落地时需要 |

校验：

```bash
python3 --version    # 期望 3.11+
node --version       # 期望 v18+
```

---

## 2. 目录与关键命令速查

```
src/
├── board_ir.py              # L1 统一中间表示（含 ManufacturingFeatures）
├── readers/                 # L2 kicad / eprj3 reader
├── eprj3/                   # L2 eprj3 格式层（确定性）
├── writers/                 # L2 回写器：DryRun + RealCLI（M1）
├── process_capability/      # M5 工艺能力库：规则/特征/M 真实评分
├── observability/           # M6 诊断收集器 + 集中工程默认
├── mcp_gov/                 # M2 MCP 治理：校验/熔断/门控/Token/HITL
├── multiagent/              # M3 多 Agent：DAG/路由/Critic/回滚/编排
├── scoring.py               # L3 RI 评估（M 维已实化）
├── solver.py                # L3 载流/温升/微带阻抗
├── repair.py / docgen.py / lcsc.py / mcp_client.py / llm_client.py
├── experts/                 # 13 专家库
└── orchestrator.py          # L5 端到端编排
tests/                       # 7 个测试套件 + 变异测试 + 夹具
```

端到端：

```bash
# 评估 + 文档补全 + 提质，生成报告
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb \
        --report reports/out.json

# 许愿模式：13 专家按 DAG 整链运行
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb \
        --wishful --report reports/wishful.json
```

---

## 3. 全量离线验证（零凭证即可跑）

建议统一加 `PYTHONDONTWRITEBYTECODE=1`，避免生成 `__pycache__`。

### 3.1 全量 Python 测试

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tests/run_all.py
```

预期：7 个套件全部通过，累计 **119** 用例。

| 套件 | 预期 | 覆盖 |
|---|---|---|
| tests/run_tests.py | 14/14 | 原有核心流水线（解析/文档/供应链/求解/专家） |
| tests/test_eprj3.py | 48/48 | eprj3 格式层专项 |
| tests/test_observability.py | 6/6 | M6 诊断与配置 |
| tests/test_process_capability.py | 10/10 | M5 工艺规则与 M 评分 |
| tests/test_mcp_gov.py | 18/18 | M2 校验/熔断/门控/Token/HITL |
| tests/test_multiagent.py | 13/13 | M3 DAG/路由/Critic/回滚/编排 |
| tests/test_real_writer.py | 10/10 | M1 真实回写守卫/审批/一致性 |

也可单独运行任一套件，例如：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_mcp_gov.py
```

### 3.2 官方 Node 格式校验

```bash
for f in $(find tests -name '*.epcb2' | sort); do
  node reference/format_skill/validate-source.js "$f" --json
done
```

预期：每个夹具 `ok=true`、`errors=0`。当前内置夹具：

- `tests/fixtures/demo_sensor.eprj3/pcb/main.epcb2`
- `tests/fixtures/consistency.eprj3/pcb/main.epcb2`

### 3.3 变异测试（反假绿）

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tests/mutation_test.py
```

预期：**10/10 KILLED**。每个变异都能让对应测试失败，证明测试有效、无假绿。

### 3.4 确定性核对

```bash
PYTHONDONTWRITEBYTECODE=1 python3 src/orchestrator.py \
        data/samples/pic_programmer.kicad_pcb --report /tmp/a.json
PYTHONDONTWRITEBYTECODE=1 python3 src/orchestrator.py \
        data/samples/pic_programmer.kicad_pcb --report /tmp/b.json
cmp /tmp/a.json /tmp/b.json && echo "逐字节一致"
```

---

## 4. 本机接线清单（凭证与步骤）

云端代码已就绪，以下凭证**全部经环境变量或构造参数注入，不写进源码**。
未提供时对应能力优雅降级，绝不伪装已实测。

### 4.1 LLM（OpenAI 兼容接口）

| 环境变量 | 说明 |
|---|---|
| `LLM_BASE_URL` | OpenAI 兼容服务地址 |
| `LLM_API_KEY` | API key |
| `LLM_MODEL` | 模型名 |

```bash
export LLM_BASE_URL="https://your-endpoint/v1"
export LLM_API_KEY="sk-xxxx"
export LLM_MODEL="your-model"
```

未配置时自动使用 `FallbackLLM`（确定性模板，`is_fallback=True`），流程仍可跑，
但文档/电路方案为回退模板，需人审。

### 4.2 立创 MCP token（供应链）

| 环境变量 | 说明 |
|---|---|
| `LCSC_MCP_TOKEN` | 立创商城 MCP 鉴权 bearer token |
| `LCSC_MCP_REFRESH_TOKEN` | 可选，OAuth 刷新用 |

MCP 地址：`https://agent.szlcsc.com/mcp`。
工具名不写死：首次调用时经 `mcp_gov.calibrate` 用 `list_tools` 校准，
未命中显式报错（无 `names[0]` 兜底）。未配置 token 时供应链维度降级，
单器件查询失败进 `Diagnostics`，不静默跳过。

### 4.3 立创EDA 专业版登录态与真实回写（M1）

真实回写有双重守卫，必须显式开启：

```bash
# 1) 确认 lceda-pro 已安装并完成账号登录（本机登录态由客户端持有）
# 2) 显式开启真实回写总开关
export CHIPREVIVE_ALLOW_REAL_WRITE=1
```

- 未设置该变量时，`RealCLIWriter` 拒绝实例化，`select_writer()` 一律返回 `DryRunWriter`。
- 真实命令执行经 `CLITransport` 的注入式 `runner`；未注入 runner 时首次执行显式报错，
  不伪装成功。workbuddy 需把本机 lceda-pro 扩展/CLI 的实际调用封装为
  `runner(command) -> dict` 并构造注入（见 §5）。
- 每条变更须 `approved=True`（HITL 批准），未批准不写。
- 写入后依次等待 `waitForPersistReady` 与 `waitForAllDocsConsistent`，超时返回失败。

### 4.4 下单

下单属高风险写操作，云端**不实现自动下单**。workbuddy 在本机完成真实回写、
人审确认后，通过 lceda-pro 客户端人工下单；Agent 仅负责把工程做到可下单状态并
给出 RI/文档/供应链证据，不绕过平台风控。

---

## 5. 真实回写接线示例（本机代码）

```python
from writers import CLITransport, RealCLIWriter
from board_ir import BoardIR

# 把本机 lceda-pro 扩展/CLI 的真实调用封装为 runner
def my_runner(command: dict) -> dict:
    method = command["method"]
    # 这里对接本机扩展/CLI 的真实 IPC；返回值须含 ok/ready/consistent 字段
    if method == "submit":
        return {"ok": True}
    if method == "waitForPersistReady":
        return {"ready": True}
    if method == "waitForAllDocsConsistent":
        return {"consistent": True}
    raise RuntimeError("未知方法")

transport = CLITransport("my_project", runner=my_runner)
writer = RealCLIWriter(transport, target="my_project")
result = writer.write_project(BoardIR(), target="my_project")
assert result.ok and result.dry_run is False
```

HITL 统一契约（M2 与 M3 共用）：`hitl(subject) -> bool`。

```python
from mcp_gov import CallbackHITL
hitl = CallbackHITL(lambda subject: confirm_with_engineer(subject))
```

---

## 6. 故障排查

| 现象 | 原因 / 处理 |
|---|---|
| `RealWriteError: 云端环境默认禁止真实回写` | 未设置 `CHIPREVIVE_ALLOW_REAL_WRITE=1`，或当前应使用 DryRun |
| `RealWriteError: 本机 CLI runner 未注入` | 未把本机 lceda-pro 调用封装为 runner 注入，见 §5 |
| `TokenError: 未配置 token` | 缺少对应环境变量；设置后重试，否则该能力保持降级 |
| `ToolNotFoundError` | list_tools 中无匹配工具，检查 MCP 权限/服务，不可用 names[0] 兜底 |
| `BreakerOpenError` | 连续失败触发熔断，等待恢复超时或排查底层服务后重试 |
| `waitForPersistReady/...Consistent 超时` | 工程未持久化/多文档不一致，检查 lceda-pro 状态后重跑 |
| 出现 `__pycache__` | 命令未加 `PYTHONDONTWRITEBYTECODE=1`，删除后重跑 |

---

## 7. 验收清单（交付前自检）

- [ ] `tests/run_all.py`：10 套件 214 用例全绿（离线验收须清除 `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` / `LCSC_MCP_TOKEN` / `LCSC_MCP_REFRESH_TOKEN`，见 `docs/known_boundaries.md` 边界 6）
- [ ] Node `validate-source.js`：全部夹具 ok=true
- [ ] `mutation_test.py`：10/10 KILLED
- [ ] 重复运行逐字节一致（确定性，离线 FallbackLLM 模式）
- [ ] 工作树无 `__pycache__` / `.git` / `_backup` / 临时文件
- [ ] 无硬编码密钥、无 TODO/NotImplementedError（抽象基类除外）、无过期链接
- [ ] 全新目录解压后复跑全部测试通过

## 8. v1.3 新增：专家层可执行几何提案与已核对料号 sidecar

### 8.1 专家层几何提案（003-高1）

`LayoutExpert` 对实测低于 IPC-2221 阈值的电源网络产出结构化几何提案
（`Proposal.payload={net, from_mm, to_mm, basis}`、`dimension='M'`、
`dry_run=False`、稳定 `key`），与 `RepairEngine` D4 共用 `src/geometry.py`
的 `apply_geometry_payload` / `geometry_validator` / `geometry_key`。

- 默认安全策略为 `AutoDeny`：未显式批准时不写 IR，诊断记
  `WRITE_DENIED_BY_HITL`。
- 显式批准仅作用于**内存 BoardIR**（不物化 `.eprj3`），且仍须通过独立
  Critic 与结构越界校验；CLI 开关：

```bash
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb \
  --multiagent --approve-geometry --report /tmp/ma.json
```

报告中的 `geometry_approval` 显式区分
`safety_default:auto_deny` 与 `explicit:auto_approve_in_memory_ir`。
真实写盘仍受 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True` 门控。

### 8.2 已核对立创编号 sidecar（003-高2）

工程同名 sidecar `<stem>.lcsc_map.json` 只载经真实立创 MCP 按
「型号/参数 + THT 封装 + 现货」三项核对过的 `product_code`。
`src/partno.py` 在解析后注入 `Component.lcsc/mpn`；`run_pipeline` 默认
读取 sidecar 构造已核对快照 supply，`run_auto_supply_pipeline` 与桌面
`app/backend.py` 则按真实编号逐件实时查料。未列入 sidecar 的器件保持
无料号与 `unknown`，S 维按真实现货率计分，不硬凑满分。

重新生成映射与证据（需本机 OAuth 凭据）：

```bash
python3 scripts/build_pic_partno_map.py
```

产物：`data/samples/pic_programmer.lcsc_map.json`、
`reports/pic_programmer_partno_evidence.json`。

## 9. v1.4 新增：显式料号审批单与只读能力快照

### 9.1 指挥端显式审批单（004-1）

`scripts/build_partno_review.py`（需本机 OAuth 凭据）用真实立创 MCP 生成
`docs/pic_programmer_partno_review.md` 与 `reports/pic_programmer_partno_review.json`，
按「封装变更 / 等效替代 / 型号确认」分组列出真实候选与库存。脚本**不自动批准**。

指挥端确认后生成审批单：

```bash
python3 scripts/apply_partno_approval.py --groups A,B1,B2,C1,C2,C3,C4,C5 \
  --approved-by "指挥端" [--override C4=Cxxxx,D10=Cyyyy]
```

产物 `<stem>.lcsc_approval.json` 与 sidecar 合并加载（审批优先）。每条必须含
`status='approved'`、`approved_by`、`reason`、真实 `product_code` 与现货状态；
`--override` 料号经真 MCP 现货核对才写入。撤销审批：`--clear`。
审批事件在报告中记为 `PARTNO_APPROVAL_APPLIED` / `PARTNO_APPROVAL_REJECTED`。

S 维分母只含 BOM 采购器件；`MountingHole:`、`Jumper:SolderJumper`、
`Fiducial:`、`Logo:` 作为 PCB 工艺结构件排除并在详情中披露。

### 9.2 板厂能力快照只读基线（004-2）

```bash
python3 scripts/fetch_capabilities.py   # 仅人工执行时联网刷新
```

快照 `src/process_capability/capabilities_snapshot.json` 含
`source/version/fetched_at/sha256/source_excerpt/update_policy`；
运行时 `default_profile()` / `available_profiles()` 只读加载并校验 sha256，
不联网、不自动更新，校验失败回退内置常量。更新频率建议：板厂能力页变更时
或每季度人工复抓一次，并把新旧快照 sha256 记入 CHANGELOG。

### 9.3 D30 扩展矩阵（004-3）

`solver.ipc2152_capacity_matrix` / `required_width_ipc2152` 给出
1oz/2oz × 外层/内层 × 1-2L/4L+ 一阶载流矩阵；`stackup_impedance`
按 2 层微带、4+ 层带状线联动单端/差分阻抗，系数显式标 `assumed`，
`StackupImpedanceExpert` 在 `metrics` 中附可制造性校核。

## 10. v1.5 新增：全文件 SHA256 校验与 D30 完整矩阵/联立校核

### 10.1 能力快照只读基线

```bash
python3 scripts/fetch_capabilities.py   # 仅人工执行时联网刷新；主线与桌面版同源复制
```

快照 `capabilities_snapshot.json` 内含 `source/version/fetched_at/sha256/`
`source_excerpt/source_exact/update_policy/profiles[].derivation`，`sha256`
覆盖除自身外的**全部**快照内容。运行时 `load_snapshot()` 校验全文件哈希与
结构，任何阈值/原文/策略/哈希被改或 JSON 损坏均回退内置 4 档常量；
`snapshot_info()` 的 `integrity` 明确标记 `sha256_verified` 或 `fallback_builtin`。
`run_pipeline` / `run_multiagent_pipeline` / 桌面 `run_project` 报告均含
`capability_snapshot` 字段，便于核查实际生效基线。

四档原文（JLCPCB 能力页，2026-12-30）：

| profile | 线宽/间距 (mm) | 钻孔 / PTH 环宽 (mm) | 来源 |
|---|---|---|---|
| `JLCPCB_FR4_1oz_1-2L` | 0.10 / 0.10 | 0.20 / 0.18 | page_exact |
| `JLCPCB_FR4_1oz_4L+` | 0.09 / 0.09 | 0.20 / 0.20 | page_exact |
| `JLCPCB_FR4_2oz_1-2L` | 0.16 / 0.16 | 0.25 / 0.254 | page_exact |
| `JLCPCB_FR4_2oz_4L+` | 0.15 / 0.15 | 0.25 / 0.254 | page_exact |

### 10.2 D30 完整 8 组矩阵与载流/阻抗联立

`solver.ipc2152_full_matrix(width_mm, rise_c)` 一次返回 1oz/2oz × 外层/内层 ×
1-2L/4L+ 全部 8 组一阶载流（全标 `assumed`）；`solver.solve_stackup_constraints()`
把 `required_width_ipc2152` 反解线宽与 `stackup_impedance` 单端/差分阻抗联立，
返回 `min_width_current_mm`、`width_for_impedance_mm`、`suggested_width_mm`、
`feasible` 与 `conflict`。`StackupImpedanceExpert.metrics` 同时输出
`ipc2152_full_matrix`、`stackup_co_design` 与 `stackup_manufacturability`
（含 `page_exact_limit` / `page_exact_ok` 与 `snapshot_sha256`）；不满足原文
极限时记 `D30-01`。所有一阶闭式结果均为估算，最终须场求解或板厂阻抗条确认。
