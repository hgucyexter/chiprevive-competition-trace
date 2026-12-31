# 模型接入与兼容性验证记录

> 赛事要求：使用模型的作品须提供可复现的运行记录，至少验证一家厂商；每家通过验证的厂商须注明**模型名称及版本**，并附**测试样例、预期结果及运行命令**。只统计实测通过的厂商，同一家只计一次；实测通过越多兼容性加分越多。
>
> 本仓库**只列实测通过者**，未实测厂商不计数、不写成"已验证"。

---

## 1. 已验证厂商（实测通过）

| 字段 | 内容 |
|---|---|
| 厂商 | **DeepSeek**（深度求索） |
| 模型名称及版本 | **`deepseek-chat`**（DeepSeek 官方 API 的 OpenAI 兼容模型 ID；本次通过 `LLM_MODEL=deepseek-chat` 调用；API 响应未单独返回内部版本号，实际生效版本以 2026-12-30 厂商 API 为准） |
| 接入方式 | 云端 API（OpenAI 兼容 Chat Completions）：`LLM_BASE_URL=https://api.deepseek.com/v1` |
| 代码位置 | `cloud/src/llm_client.py`、`desktop/app/backend.py`；未配置时 `FallbackLLM.is_fallback=True` 并如实披露，不冒充真实 |
| 作品版本 | ChipRevive **v1.6**（2026-12-30 口径，仓库 tag `v1.6` / commit 见 `docs/DEV_RECORD.md`） |
| 测试样例 | `cloud/data/samples/pic_programmer.kicad_pcb`（63 器件 / 111 网络 / 3 层板，56 个 BOM 采购件）+ sidecar `pic_programmer.lcsc_map.json`（39 条）+ 显式审批 `pic_programmer.lcsc_approval.json`（17 条） |
| 同组样例 | 同一版本、同一输入文件、同一预期断言（见下），区别只在模型厂商环境变量 |
| 结论 | **实测通过**（`real_api={'llm': True, 'lcsc': True}`，`refinement.critic_independent=True`） |

### 预期结果（实测逐项一致）

| 断言 | 预期值 | 2026-12-30 实测（归档证据） | 2026-12-31 复验（case5 脚本） |
|---|---|---|---|
| 真实 LLM 生效 | `real_api.llm = True` | True | 见 `cases/case5_real_api.py` 输出 |
| 真实立创 MCP 生效 | `real_api.lcsc = True` | True | 同上 |
| 终态 RI | `final.ri = 98.0`；D 25 / S 35.0 / M 25.0 / C 13 | 98.0（25 / 35.0 / 25.0 / 13） | 同上 |
| 初态 RI | `initial.ri = 73.0`（文档落盘前 D=0） | 73.0 | 同上 |
| 供应链现货 | 56/56 BOM 采购件 `instock`（`supply_map` 56 条全 `instock`） | 56/56 | 同上 |
| 文档落盘 | 5 个：`README.md`、`BOM.md`、`FAB.md`、`ASSEMBLY.md`、`TEST.md`，`DOC_FACT_MISMATCH=0` | 5/5 | 同上 |
| 料号注入 | `partno.injected=56 / component_total=63`（7 个非采购件排除） | 56 / 63 | 同上 |
| 独立 Critic | `refinement.critic_independent = True` | True | 同上 |
| 降级标识 | 非回退模式（`is_fallback=False`） | 真实接口 | 同上 |

### 运行命令

```bash
# 1) 配置凭证（示例为 DeepSeek；密钥只放环境变量，不写入仓库）
set LLM_BASE_URL=https://api.deepseek.com/v1
set LLM_API_KEY=<你的 DeepSeek API Key>
set LLM_MODEL=deepseek-chat
set LCSC_MCP_TOKEN=<你的立创商城 MCP access token>
#   立创 MCP 也可使用 %LOCALAPPDATA%\ChipRevive\lcsc_oauth.json（OAuth 2.0 + PKCE，scope mcp:invoke）

# 2) 运行同一组测试样例
python cases/case5_real_api.py
```

预期输出（`[PASS] 案例 5 · 真 API 端到端`）：`real_api={'llm': True, 'lcsc': True}`、`RI=98.0=25+35.0+25.0+13`、`initial=73.0`、`56/56 instock`、5 文档落盘，退出码 0。

### 运行记录（可核验证据）

- 归档报告（JSON 含 `initial`/`final`/`sub`/`supply_map`/`partno`/`documents_persisted`/`diagnostics`）：`evidence/real_api/20261230_195509_pic_programmer.json`
- 同名可读摘要：`evidence/real_api/20261230_195509_pic_programmer.md`
- 5 个落盘文档快照：`evidence/real_api/docs_20261230_195449/`（`README.md` / `BOM.md` / `FAB.md` / `ASSEMBLY.md` / `TEST.md`）
- 原始运行时间：2026-12-30 19:54:30–19:55:09（39s，含加载）；`generated_at="2026-12-30 19:55:09"`
- 复验记录：`cases/case5_real_api.py` 已于 2026-12-31 在本仓库 v1.6 源码上实测通过（同一测试样例与同一组断言）

> 说明：真实 LLM 输出文本非逐字节一致（模型响应本身有随机性），因此**确定性验收**（案例 1–4）在清除全部凭证的隔离环境执行；本记录中真实 API 的评分数值与结构断言以 `case5_real_api.py` 的确定性字段断言为准，文本内容以归档快照为准。

---

## 2. 兼容性现状（如实披露，不虚报）

| 厂商 | 模型名 | 是否实测通过 | 计入兼容性家数 |
|---|---|---|---|
| DeepSeek | `deepseek-chat` | ✅ 是（2026-12-30 实测，2026-12-31 复验） | **1** |
| 其他 OpenAI 兼容厂商 | —— | ❌ 未实测（接口层可配置，但无本机运行记录） | 0（不计数） |

**接入层事实**：模型客户端仅依赖 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` 三个环境变量，走标准 OpenAI 兼容 `/chat/completions` 协议（`cloud/src/llm_client.py`）。因此换厂商只需换环境变量；但按赛事规则，**未实际跑通的厂商不计分、本仓库也不声称已验证**。

**同版本同测试样例的多厂商复验流程**（欢迎评委/后续维护者按此扩展）：

1. 保持代码版本不变（tag `v1.6`），仅替换环境变量为另一家 OpenAI 兼容厂商的 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`；
2. 运行 `python cases/case5_real_api.py`，保存输出与报告到 `evidence/real_api/<日期>_<厂商>_pic_programmer.json`（加 `--save-report` 或手动复制脚本临时目录输出）；
3. 在本文 §1 表新增一行，注明模型名/版本、运行时间、报告路径；
4. 同一家厂商只计一次；只登记实测通过者。

---

## 3. 与本地 Agent 宿主的关系

- 项目本身是 **独立 Agent / Workflow 形态**：多 Agent DAG（13 专家 5 阶段）+ 独立 Critic 红蓝角色 + HITL 审批 + Trace，可在任意 Agent 宿主或直接命令行运行；本仓库的复现不依赖特定宿主。
- 模型调用可走云端 API（本记录）或兼容的本地/云端端点（只要实现 OpenAI 兼容协议）；工具生态侧通过 MCP 接入立创商城，通过官方 `lceda-pro` CLI runner 接嘉立创 EDA（真实回写需显式门控，当前可用通道为原理图 Source API）。

---

*统一参赛话题：`#嘉立创EDA AI生态热身赛`*
