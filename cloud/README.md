# 芯活 ChipRevive —— 开源工程可复刻性评估与逆向提质智能体

> 让沉睡的开源工程，变成能一键复刻的活订单。

**DRC 告诉你板子能不能造，芯活告诉你能不能复刻、怎么把它救活。**

开源硬件平台上大量工程因**器件停产、文档不全、设计缺陷**，成为"看得见、做不出"的沉睡资产。芯活对工程做可复刻性评估，逆向补全文档，并通过人机协同闭环提质，帮助用户顺畅复刻下单。

---

## 一、三大能力

| 能力 | 做什么 | 性质 |
|---|---|---|
| **① 评估** | 解析工程，接实时供应链，输出可复刻性指数 RI（0–100）与三档结论，诊断卡点 | 确定性计算 |
| **② 文档补全** | 从网表/BOM 反推 README、BOM、装配、测试文档草稿 | LLM，人审确认 |
| **③ 迭代提质** | 多模型红蓝 + 多轮生成-验证-回滚，提分才保留 | LLM + 验证闭环 |

RI 由四个子维度构成：文档 D（25）、供应链 S（35）、可制造性 M（25）、复杂度 C（15）。

---

## 二、许愿式开发与专家矩阵

在三大核心能力之上，芯活按 OmniWorker 多 Agent 工作流挂载 **13 个可插拔专家**，
把官方参考方向（电源/嵌入式/DFM/改版/叠层阻抗/Layout/仿真/板壳/SI-PI/DDR/
窄域生成/工程重构/子系统移植/Datasheet 建库）编排成端到端"许愿"闭环：

```
需求 → 选型 → 原理图 → 仿真 → Layout → DFM/安全评审 → 人审 → 可下单工程
```

| 阶段 | 专家 |
|---|---|
| design | power 电源、embedded 嵌入式、narrowgen 窄域生成 |
| simulate | simulation 一阶仿真 |
| layout | layout、stackup_imp 叠层阻抗、enclosure 板壳 |
| review | safety 安全裕量、si_pi、ddr |
| transform | subsystem 子系统移植、reconfigure 工程重构、datasheet 建库 |

**差异化：不做裸"许愿开发"（红海），做"保证可复刻的许愿开发"**——
许愿板同样用 RI 兜底，证明真的能造、能下单。专家统一契约
`analyze(ir, context) -> ExpertResult`，可逐个生长、由 Planner 按 DAG 调度。

---

## 三、快速开始

环境：Python 3.11+，核心零第三方依赖。

```bash
# 端到端跑一个工程并生成报告
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb \
        --report reports/out.json

# 许愿模式：13 专家按 DAG 整链运行
python3 src/orchestrator.py data/samples/pic_programmer.kicad_pcb \
        --wishful --report reports/wishful.json

# 全量自检（7 套件，119 项）
PYTHONDONTWRITEBYTECODE=1 python3 tests/run_all.py

# 官方 Node 格式校验（全部夹具 ok=true）
for f in $(find tests -name '*.epcb2'); do
  node reference/format_skill/validate-source.js "$f" --json
done

# 变异测试（反假绿，10/10 KILLED）
PYTHONDONTWRITEBYTECODE=1 python3 tests/mutation_test.py

# 本机部署/接线/真实回写详见
# docs/runbook.md

# 采集开源工程摘要（合规，先限量验证）
python3 scripts/collect.py --limit 20 --out data/raw/projects.jsonl
```

---

## 四、配置（可选，不配置自动回退）

| 环境变量 | 作用 |
|---|---|
| `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` | OpenAI 兼容 LLM；未配置时用规则回退，流程仍可跑 |
| `LCSC_MCP_TOKEN` / `LCSC_MCP_REFRESH_TOKEN` | 立创商城 MCP 鉴权 token（及可选刷新）；未配置时供应链维度降级 |
| `CHIPREVIVE_ALLOW_REAL_WRITE` | 真实回写总开关，须显式置 `1`；默认关闭，云端永不真实落盘 |

立创 MCP：`https://agent.szlcsc.com/mcp`，OAuth 授权服务器 `https://passport.jlc.com`，scope `mcp:invoke`。
工具名经 `mcp_gov` 用 `list_tools` 校准（无 `names[0]` 兜底）；HITL 统一契约 `hitl(subject) -> bool`。
完整本机接线（LLM/MCP/lceda-pro 登录态/下单）见 `docs/runbook.md`。

---

## 五、目录结构

```
chiprevive_cloud/
├── src/
│   ├── board_ir.py          # L1 统一中间表示（含 ManufacturingFeatures）
│   ├── readers/             # L2 kicad / eprj3 reader（插件式）
│   ├── eprj3/               # L2 eprj3 格式层（确定性、零 LLM）
│   ├── writers/             # L2 回写器：DryRun + RealCLI（M1）
│   ├── process_capability/  # M5 工艺能力库：规则/特征/M 真实评分
│   ├── observability/       # M6 诊断收集器 + 集中工程默认
│   ├── mcp_gov/             # M2 MCP 治理：校验/熔断/门控/Token/HITL
│   ├── multiagent/          # M3 多 Agent：DAG/路由/Critic/回滚/编排
│   ├── scoring.py           # L3 RI 评估引擎（M 维已实化）
│   ├── solver.py            # L3 IPC-2221 载流/温升、微带阻抗
│   ├── mcp_client.py        # 横切 标准 MCP 客户端
│   ├── lcsc.py              # L4 立创供应链封装
│   ├── llm_client.py        # 横切 LLM 客户端 + 回退
│   ├── docgen.py            # L4 文档逆向补全
│   ├── repair.py            # L4 迭代提质引擎（真实回滚）
│   ├── experts/             # L4 13 专家库（统一契约 + 注册表）
│   └── orchestrator.py      # L5 端到端编排（含 --wishful）
├── scripts/collect.py       # 摘要采集
├── tests/                   # 7 套件（119 项）+ 变异测试 + 夹具
├── data/                    # 样本与原始数据
├── reference/               # 官方格式参考离线副本（含校验器）
├── reports/                 # 评估报告
└── docs/                    # runbook、竞品验证、许愿架构等
```

---

## 六、实测结果（按真实 / 占位分表）

### 6.1 真实生效（本会话已复现）
| 能力 | 实测结果 |
|---|---|
| KiCad 解析 | 63 器件 / 111 网络 / 3 铜层 |
| 文档补全 | RI **38 → 61**，D 维度真实 +23 |
| 供应链分档（注入数据） | 全现货 S=35；半数停产 S=17.5 |
| 求解器 | 1mm 线(1oz)载流 2.39A；2A 需线宽 0.78mm；微带阻抗 33.7Ω |
| 安全专家 | 去耦配比 1.33 电容/IC |
| 板壳专家 | 外壳尺寸 + 6 安装孔（基于坐标包围盒） |
| 自检 | **7 套件 119/119 通过**；Node 校验全 ok=true；变异测试 10/10 KILLED；源码级检查无硬编码密钥 |

### 6.2 占位 / 降级（未真实生效，不夸大）
| 能力 | 现状 | 落地条件 |
|---|---|---|
| 电路类回写 | `RealCLIWriter` 代码就绪（守卫/审批/一致性等待齐备），云端默认 DryRun | 本机设置 `CHIPREVIVE_ALLOW_REAL_WRITE=1` 并注入 lceda-pro runner |
| `.eprj3` 解析 | 真实确定性解析器已落地（48 项专项测试）；更大规模真实工程回归待本地补充 | 真实样本回归库 |
| LLM / MCP | 无 key，规则回退；M2 治理/熔断/门控/校准代码就绪 | 配置凭证 |
| SI/PI、DDR、建库 | 一阶估算/接口契约 | 专业工具，非精确仿真 |
| 窄域生成 | 模板化方案，非真实工程 | 本地 CLI 实例化 |

---

## 七、边界声明

- 不做无条件信任的一键改板，写操作须人审、可回滚
- 不承诺"改到天花板"，只承诺可验证、可量化的提质
- 一阶闭式估算，不替代精确场仿真与工程师签核
- **窄域生成(narrowgen)不等于"从零自动出板"**：只产出模板化方案与参数，
  实例化须经人审 + 本地 CLI，不宣称全自动
- 数据走公开 sitemap 与官方 MCP，不绕过 WAF、不调用内部 API
- 采集遵守 robots：该 robots 对 AI 爬虫基本 Disallow，属灰色地带，
  仅做限量、限速的公开摘要采集，不做全量抓取

---

对应嘉立创EDA「AI 驱动硬件开发工具生态热身赛」AI Agent 赛道。
