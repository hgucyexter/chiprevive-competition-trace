# 测试案例说明（安装步骤 / 运行命令 / 预期结果）

> 赛事要求：仓库至少包含 **3 个可运行的测试案例**，README 写明安装步骤、运行命令和各案例的预期结果。
> 本仓库实际提供 **5 个案例**：案例 1–4 完全离线、无需任何凭证、确定性、跨平台；案例 5 为真实 API 端到端（需自备凭证）。

---

## 0. 安装步骤

| 项 | 要求 | 说明 |
|---|---|---|
| Python | **3.11 及以上** | 核心代码仅用标准库，**零第三方依赖**，不需要 `pip install` |
| 操作系统 | Windows / macOS / Linux | 案例 1–4 跨平台；案例 5 使用 Windows 桌面后端（`desktop/app/backend.py`） |
| Node.js（可选） | 18 及以上 | 仅用于官方格式校验器 `cloud/reference/format_skill/validate-source.js`；不装 Node 不影响案例 1–5 |
| 凭证 | 案例 1–4 **不需要**；案例 5 **需要** | 离线案例会自动清除 `LLM_*` / `LCSC_*` / `CHIPREVIVE_ALLOW_REAL_WRITE` 环境变量，保证确定性 |

获取代码：

```bash
git clone https://github.com/hgucyexter/chiprevive-competition-trace.git
cd chiprevive-competition-trace
```

Windows 下命令中的 `python` 若不可用，请换成 `py -3`；macOS/Linux 请用 `python3`。

---

## 1. 一键运行（离线 4 案例）

```bash
python cases/run_cases.py
```

预期汇总（2026-12-31 实测约 16 秒）：

```
================================================================
汇总
================================================================
  [PASS] 离线全量护栏（14 套件 290/290）（9.2s）
  [PASS] 多代理几何提案：默认拒绝 vs 显式批准（2.7s）
  [PASS] 许愿模式：13 专家 5 阶段 DAG（1.5s）
  [PASS] 异常处理：无凭证自动查料诚实降级（1.8s）

全部案例通过。
```

退出码 0 表示全部通过。加 `--real` 可追加案例 5（需凭证，未配置时显示 `[SKIP]` 而非失败）。

---

## 2. 案例逐项说明

### 案例 1 · 离线全量护栏（14 套件 290/290）

- **目的**：验证全部源码的回归、契约、评分、MCP 治理、多 Agent、能力快照等 14 个套件；确定性、凭证隔离。
- **运行命令**：
  ```bash
  python cases/case1_guardrail.py
  # 等价于：
  cd cloud
  env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL -u LCSC_MCP_TOKEN -u LCSC_MCP_REFRESH_TOKEN -u CHIPREVIVE_ALLOW_REAL_WRITE PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py
  ```
- **预期结果**（退出码 0）：
  - 标准输出末尾：`全部 14 个 Python 套件通过，预期用例累计：290`
  - 案例脚本打印 `[PASS]` 并逐项 `[OK]`；耗时约 9–12 秒。
- **附加反假绿验证（可选，需 Node.js）**：
  ```bash
  python cloud/tests/mutation_test.py     # 预期：10/10 KILLED
  cd cloud
  node reference/format_skill/validate-source.js tests/fixtures/demo_sensor.eprj3/pcb/main.epcb2    # 预期 0 error / 0 warning
  node reference/format_skill/validate-source.js tests/fixtures/consistency.eprj3/pcb/main.epcb2  # 预期 0 error / 0 warning
  ```

### 案例 2 · 多代理几何提案：默认拒绝 vs 显式批准（仅写内存 IR）

- **目的**：同一输入只切换 `--approve-geometry`，演示安全护栏的默认拒绝与显式批准两态，证明"不自动改板"。
- **运行命令**：
  ```bash
  python cases/case2_geometry_approval.py
  # 手工复现：
  cd cloud
  python src/orchestrator.py data/samples/pic_programmer.kicad_pcb --multiagent --report /tmp/deny.json
  python src/orchestrator.py data/samples/pic_programmer.kicad_pcb --multiagent --approve-geometry --report /tmp/approve.json
  ```
- **预期结果**（退出码 0）：
  - 默认模式：`geometry_approval = "safety_default:auto_deny"`；trace 含 `denied:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm`；无 `GEOMETRY_APPLIED_IN_IR`；`writes=0`；`critic_independent=true`；DAG 5 层。
  - 显式批准：`geometry_approval = "explicit:auto_approve_in_memory_ir"`；trace 含 `IR_GEOMETRY_APPLIED:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm`；诊断含 `GEOMETRY_APPLIED_IN_IR`；`writes=1`；**真实样例 RI 不虚增**（`initial=final=38.0`）；只改内存 IR，不物化 `.eprj3`。

### 案例 3 · 许愿模式：13 专家 5 阶段 DAG 整链

- **目的**：演示 13 个可插拔专家按 DAG 分 5 阶段整链运行，并以 RI 兜底可复刻性。
- **运行命令**：
  ```bash
  python cases/case3_wishful_experts.py
  # 手工复现：
  cd cloud
  python src/orchestrator.py data/samples/pic_programmer.kicad_pcb --wishful --report /tmp/wishful.json
  ```
- **预期结果**（退出码 0）：
  - 命令行：`许愿模式：13 专家 | critical 1 | warning 4 | RI 38.0`
  - 报告：`expert_count=13`、`len(results)=13`、`stages=['design','simulate','layout','review','transform']`、`n_critical=1`、`n_warning=4`、`replicability.ri=38.0`（M=25.0、C=13）。

### 案例 4 · 异常处理：无凭证时自动查料诚实降级

- **目的**：验证条件缺失（无 `LCSC_MCP_TOKEN`）时不崩溃、不伪造现货，S 维诚实记 0 并留下诊断。
- **运行命令**：
  ```bash
  python cases/case4_supply_degradation.py
  # 手工复现（清除真实凭证后）：
  cd cloud
  env -u LCSC_MCP_TOKEN -u LCSC_MCP_REFRESH_TOKEN -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL python src/orchestrator.py data/samples/pic_programmer.kicad_pcb --auto-supply --report /tmp/degraded.json
  ```
- **预期结果**（退出码 0）：
  - 命令行：`查料状态: 降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）`；`RI: 38.0 -> 63.0（需补全/替代）`
  - 报告：`initial.ri=38.0`、`final.ri=63.0`；`final.sub = D 25 / S 0.0 / M 25.0 / C 13`；`diagnostics` 含 `LCSC_SUPPLY_UNAVAILABLE`。

### 案例 5 · 真 API 端到端（可选，需自备凭证；Windows）

- **目的**：真实调用 DeepSeek（OpenAI 兼容 API）与立创商城 MCP，真实落盘报告与 5 个生产文档；对应 `docs/MODEL_VERIFICATION.md` 的验证记录。
- **准备凭证**（任选自有有效凭证，仓库不含任何密钥）：
  ```bash
  set LLM_BASE_URL=https://api.deepseek.com/v1
  set LLM_API_KEY=<你的 DeepSeek API Key>
  set LLM_MODEL=deepseek-chat
  set LCSC_MCP_TOKEN=<你的立创 MCP access token>
  ```
  （立创 MCP 也可使用 `%LOCALAPPDATA%\ChipRevive\lcsc_oauth.json` 的有效 OAuth 缓存；键名与步骤见 `docs/MODEL_VERIFICATION.md`。）
- **运行命令**：
  ```bash
  python cases/case5_real_api.py
  ```
- **预期结果**（退出码 0；实测约 40–110 秒，随模型响应波动）：
  - `real_api={'llm': True, 'lcsc': True}`（`is_fallback=False`，非规则回退）
  - `final.ri=98.0` = D 25 + S 35.0 + M 25.0 + C 13；`initial.ri=73.0`
  - `supply_map` 56 条全部 `instock`（56/56）
  - `documents_persisted` 5 个文件：`README.md`、`BOM.md`、`FAB.md`、`ASSEMBLY.md`、`TEST.md`
  - `partno.injected=56 / component_total=63`（sidecar 39 + 显式审批 17；7 个非采购件排除）
  - `refinement.critic_independent=True`；`DOC_FACT_MISMATCH` 0 条；`UNRESOLVED_NO_PARTNO` 7 条（均非采购件）
- **已归档实测记录（无需重跑即可核对）**：
  - `evidence/real_api/20261230_195509_pic_programmer.json` / `.md`（`generated_at=2026-12-30 19:55:09`）
  - `evidence/real_api/docs_20261230_195449/`（5 个落盘文档快照）
- **说明**：会真实调用外部 API（消耗少量额度），**不自动下单、不自动付费、不自动改用户工程**。未配置凭证时脚本打印 `[SKIP]` 并返回退出码 2。

---

## 3. 案例与赛事要求对照

| 赛事要求 | 本仓库对应 |
|---|---|
| 至少 3 个可运行测试案例 | 案例 1–4 离线可运行 + 案例 5 真 API 案例（共 5 个） |
| 安装步骤 | 本文 §0（Python 3.11+，零第三方依赖，无需 pip） |
| 运行命令 | 本文 §1、§2；一键 `python cases/run_cases.py` |
| 各案例预期结果 | 本文 §2 逐案例列出（退出码、关键字段、输出摘要） |
| 异常处理演示 | 案例 2（默认拒绝 vs 显式批准）、案例 4（无凭证降级） |
| 真实运行记录 | 案例 5 归档报告与 5 文档快照；`docs/MODEL_VERIFICATION.md` |

*统一参赛话题：`#嘉立创EDA AI生态热身赛`*
