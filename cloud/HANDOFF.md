# 芯活 ChipRevive · 跨环境交接单（云电脑 → 本地 Windows）

> 本单是跨环境唯一真相源。本地接力前先读本单、核对云盘产物，再执行。

| 项 | 内容 |
|---|---|
| 更新日期 | 2026-12-28 |
| 当前环境 | 云电脑（Linux，vm） |
| 下一环境 | 本地 Windows（嘉立创EDA专业版 + lceda-pro CLI） |
| 立项状态 | 已通过审核 |
| 工程根目录 | chiprevive_cloud/ |

---

## 一、云电脑已完成项 + 证据

| 模块 | 文件 | 实测证据 |
|---|---|---|
| 统一中间表示 | src/board_ir.py | BoardIR 数据结构，序列化自检通过 |
| KiCad reader | src/readers/kicad_reader.py | 真实工程 63 器件/111 网络/3 铜层 |
| reader 工厂 | src/readers/__init__.py | 按格式自动选 reader |
| .eprj3 真实解析器 | src/readers/eprj3_reader.py、src/eprj3/ | 确定性解析，3 器件/3 网络/6 焊盘/2 铜层，48 项专项测试全绿 |
| RI 评估引擎 | src/scoring.py | D/S/M/C 四子维度，分档+可追溯扣分 |
| 电气求解器 | src/solver.py | IPC-2221 载流/温升、微带阻抗，数值合理 |
| MCP 客户端 | src/mcp_client.py | 标准 JSON-RPC，Bearer 鉴权，无 token 优雅降级 |
| 立创供应链封装 | src/lcsc.py | 四态归一（含 unknown），工具名经 mcp_gov 用 list_tools 校准，无 names[0] 兜底 |
| LLM 客户端 | src/llm_client.py | OpenAI 兼容 + 无 key 规则回退，含 is_fallback 能力标记 |
| 文档补全 | src/docgen.py | 回退模式也产出真实事实文档 |
| 迭代提质引擎 | src/repair.py | 多轮红蓝+真实回滚（非空操作），文档真实提分 38→61 |
| **M2 MCP 治理** | src/mcp_gov/ | 校验/熔断/写工具门控/Token/HITL 统一契约/list_tools 校准，18 项测试全绿 |
| **M3 多 Agent** | src/multiagent/ | DAG 规划/步骤级路由/独立 Critic（强制不同模型）/真实回滚/步骤 Trace，13 项测试全绿 |
| **M1 真实回写** | src/writers/real_writer.py | RealCLIWriter 代码就绪：云端守卫/审批/一致性等待，缺本机 runner 显式降级 |
| **M5 工艺能力库** | src/process_capability/ | 板厂规则（来源/版本）/几何特征/M 真实评分，消除满分占位，10 项测试全绿 |
| **M6 可观测性** | src/observability/ | 诊断收集器（替换静默 continue）+ 集中工程默认，6 项测试全绿 |
| 端到端编排 | src/orchestrator.py | 一条命令出报告，含 `--wishful` 许愿模式 |
| **M4 本机 Runbook** | docs/runbook.md | 本机部署/凭证/接线/真实回写/验收全流程 |
| **专家框架** | src/experts/base.py, registry.py | 统一契约 + 注册表，按 DAG 调度可插拔专家 |
| **13 专家库** | src/experts/{review,board,transform}_experts.py | 13 专家整链跑通，含安全/电源/嵌入式/仿真/Layout/叠层/板壳/SI-PI/DDR/子系统/重构/窄域/建库 |
| 摘要采集 | scripts/collect.py | 合规跑通，已实测 5 条真实数据 |
| 自检 | tests/run_all.py | **7 套件 119/119 通过**；Node 校验全 ok=true；变异测试 10/10 KILLED |
| 竞品验证 | docs/competitor_verification.md | 空白成立，证据存档 |
| 许愿架构文档 | docs/wishful_architecture.md | 三层能力架构 + 方向取舍（#13 首板诊断已砍） |
| 报告样例 | reports/pic_programmer_report.json、reports/pic_programmer_wishful.json | 端到端 + 许愿模式真实输出（确定性，重复逐字节一致） |

---

## 二、凭证/数据现状（重要）

- 当前云电脑**未配置任何真实 key**，LLM 与 MCP 均走"规则回退/降级"，流程可跑但不是真实智能输出
- 立创 MCP 端点可达但需 token：`https://agent.szlcsc.com/mcp`
  - OAuth 授权服务器：`https://passport.jlc.com`，scope：`mcp:invoke`
- 立创工程页 SSR 字段（title/description/keywords）可公开提取；明细 BOM/`.eprj3` 需登录态

---

## 三、本地 Windows 接力待办（按优先级）

1. **验证 CLI**：命令行执行 `lceda-pro doctor`，确认客户端可用
2. **准备真实样本**：专业版新建/打开工程并保存为本地 `.eprj3`，打包发回或本地解析
3. **申请 MCP token**：在 passport.jlc.com 授权，设置 `LCSC_MCP_TOKEN`
   - 先 `list_tools` 校准 lcsc.py 中的工具名常量
4. **配置 LLM**：选一家国内厂商（豆包/通义/DeepSeek 等），设置 `LLM_BASE_URL/LLM_API_KEY/LLM_MODEL`
5. **~~实现 eprj3_reader~~（已完成）**：真实确定性解析器已落地，48 项专项测试全绿
6. **~~真实 Writer 代码~~（已就绪，待本机接线）**：`src/writers/real_writer.py` 已实现守卫/审批/一致性等待，
   workbuddy 需把 lceda-pro 扩展/CLI 真实调用封装为注入式 `runner`，设置 `CHIPREVIVE_ALLOW_REAL_WRITE=1`
   - 红线：禁止直接写 .eprj3 文件，必须走扩展 API，否则与编辑器冲突损坏工程
   - 写后等待 waitForPersistReady / waitForAllDocsConsistent（已内置）
   - 详细步骤见 docs/runbook.md §4–§5
7. **演示视频**：跑通真实工程，录屏（无需露脸/专业剪辑），建议同时录默认流水线与许愿模式

---

## 四、已知边界与坑（勿重复踩）

- 不做无条件信任的一键改板：写操作人审、可回滚
- 不承诺"改到天花板"，只承诺可验证提质
- 电路类变更在云电脑是 dry run，**真实提分必须在本地完成**
- 文档类闭环已在云电脑真实生效（D 维度），可直接演示
- 采集遵守 robots 与限速，不绕过 WAF

---

## 五、完整文件清单

```
chiprevive_cloud/
├── README.md  SYSTEM_DESIGN.md  ARCHITECTURE.md  HANDOFF.md  .gitignore
├── src/（board_ir, scoring, solver, mcp_client, lcsc,
│        llm_client, docgen, repair, orchestrator,
│        readers/（kicad_reader, eprj3_reader）,
│        eprj3/（codec, geometry, project, model, errors）,
│        writers/（base, dry_run, real_writer）,
│        process_capability/（rules, features, m_score）,
│        observability/（diagnostics, config）,
│        mcp_gov/（hitl, validation, circuit_breaker, governance,
│                  tokens, calibration, governed_client）,
│        multiagent/（planner, router, critic, rollback, trace, orchestrator）,
│        experts/（base, helpers, registry, __init__,
│                  review_experts, board_experts, transform_experts））
├── scripts/collect.py
├── tests/（7 套件 119 项、run_all、mutation_test、fixtures/ 夹具）
├── reference/format_skill（官方格式参考 + validate-source.js）
├── data/（samples/真实工程, raw/采集样例）
├── reports/（端到端 + 许愿模式报告）
└── docs/（runbook, competitor_verification, wishful_architecture,
          omniworker_practice_intro）
```
