# ChipRevive（芯活）云端第一棒交付报告

> 日期：2026-12-28 · 统一工程根：`/home/user/artifacts/chiprevive_cloud/`
> 结论：**P0 核心 eprj3_reader 已从 `NotImplementedError` 做成真实确定性解析器，
> 基线 14/14、eprj3 专项 48/48 实跑全绿，无 Mock 冒充、无硬编码、无重依赖。**

---

## 一、两目录现状对比（以实际文件逐行精读为准）

| 维度 | v2 源码 `chiprevive_source_v2/` | workbuddy 工作目录 |
|---|---|---|
| 布局 | 扁平 `src/`，Python 标准库为主，可运行 | 结构与 v2 几乎一致 |
| eprj3_reader | **`raise NotImplementedError`（占位）** | 源码层无差异，**R4 未落地** |
| KiCad reader | 真实 S 表达式解析器（tokenize/parse） | 同 |
| Writer | 无独立类，仅 `repair.py` 内嵌 `DryRunWriter`（单方法 apply，只置 dry_run） | 同 |
| 13 专家 | 全部真实规则计算，非占位 | 同 |
| scoring/solver/docgen/lcsc/mcp_client/llm_client | 均真实实现 | 同 |
| 基线测试 | `python3 tests/run_tests.py` 13/13 绿 | 同 |
| 文档改动 | 原始 | `diff -rq` 实证**仅改 3 个文档 + 新增 1 个**：R1 `docs/competitor_verification.md` 重写、R2 `SYSTEM_DESIGN.md` 两处来源修正、R3 `README.md` 实测真实/占位分表、新增 `docs/omniworker_practice_intro.md` |

**关键判断**：workbuddy 声称的 R4（eprj3+Writer）在源码层面零改动，即未落地；本棒已真正完成。

---

## 二、两大事实独立核查（不照单全收，curl 直抓原始 URL）

1. **DeepPCB「31%」属实**（红队第 5 条不成立，是来源被误记）。arXiv:2612.22897
   摘要逐字：*"Of the 672 layouts, 652 (97%) were fully connected and passed
   KiCad's automated design rule check (DRC). Only 206 (31%) met every applicable
   engineering criterion."* 31% 与 97% 均准确，本棒已确保文档带准确链接。
   URL：https://arxiv.org/abs/2612.22897 （本轮重新抓取仍可访问）
2. **扩展广场属实**（红队第 4 条成立）。https://jlc-ext.com 精确统计**正好 50 个
   扩展**，EPRJ3 Doctor、EasyBOM、OhmWatch、KiPI、FabVerify、复用模块 AI 全部在列
   （本轮重新计数仍为 50）。差异化已诚实收窄：单点工具已有，**面向 4.3 万存量
   工程、把"评估—提质—激活"串成闭环的整合系统仍无对应**。

> 原第 3 条新华社《经济参考报》新闻佐证（具体 URL 抓取 404）已按用户要求
> 整条删除，删除闭环详见第八节。

---

## 三、统一整合与备份

- 先建 `_backup/` 整体备份：原始 v2 zip（`chiprevive_snapshot_20261228_v2.original.zip`）
  + workbuddy 全目录（`workbuddy_chiprevive_20261228/`），只读留痕。
- 以 v2 为底拷贝工程（排除 `__pycache__`），用 workbuddy 版本覆盖 3 个改动文档并
  纳入 omniworker 新文件；验证基线绿后 `git init`，现含 2 次提交。

**本棒额外发现并修复的毛病（文档-代码不一致）**：`SYSTEM_DESIGN.md` 5.2 的 D 表
原列 6 项（含"原理图"，权重 5/6/4/5/3/2=25），而 `scoring.py` 的 `DOC_ITEMS` 与
`BoardIR.Documents` 实际为 5 项（5/6/5/4/3，规则满 23）。**以可执行且被测试锁定的
代码为准，已把文档对齐为 5 项并加口径说明**（原理图是设计源非交付物，P0 不评分；
维度上限保留 25，预留 2 分扩展）。

---

## 四、架构与接口契约

完整契约见 **`ARCHITECTURE.md`**（同根目录，含目录树、分层依赖、全部公共签名、
数据模型、测试准入与契约变更流程）。要点：

- 五层依赖单向：L1 `board_ir`（BoardIR 统一中间表示，坐标统一 mm）→ L2
  readers/eprj3/writers → L3 scoring/solver → L4 repair/experts/docgen/lcsc →
  L5 orchestrator；LLM/MCP 为横切，禁止进入解析/评分核心。
- **eprj3 格式层**（`src/eprj3/`：errors/codec/geometry/project/model）：行解析、
  最终一致性裁决（ticket 大者胜→client 字典序）、空载荷/DELETE_DOC 删除、
  mil/sch 单位换算、多边形与包围盒，全部确定性零 LLM。
- **Writer 契约**：`BoardWriter.apply(change)` 与 `write_project(ir,target)`；
  云端默认 `DryRunWriter` 只登记不落盘；真实回写器须继承同接口由本地注入。

---

## 五、eprj3_reader 实现说明与测试结果

**实现**（`src/readers/eprj3_reader.py`，确定性、零 LLM、仅标准库）：
`discover → 解析 .epcb2 → 建封装索引 → 逐 PCB 段提取器件/焊盘/网络/板框/层叠 →
组装 BoardIR`，mil 统一换算 mm。

- 焊盘绝对坐标 = 封装局部坐标（含镜像/旋转）+ 器件原点；缺封装几何时**回退器件
  原点，不臆造坐标**。通孔判据 PAD `layerId==12` 或 `hole` 非空，据此推断 mount。
- 网络由 `PAD_NET` 键式 id 与 `padNet` 汇总，`NET` 声明纳入无连接网络。

**真实证据（非伪造样本）**：夹具由确定性生成器 `tests/fixtures/build_fixtures.py`
产出，并经官方 `reference/format_skill/validate-source.js` 校验全部 **`ok=true`**
（demo_sensor 三文件 0 error/warning；consistency 0 问题）。

**实跑核对（与手算一致）**：
- demo_sensor：3 器件（R1/R2 smt、J1 tht）、3 网络（VCC/GND/SIG，成员逐字正确）、
  6 焊盘、2 铜层、板框 400×200 mil = **10.16×5.08 mm**。
- 坐标含 90° 旋转：R1.p1=(1.778,2.54)、R2.p1=(5.08,1.778)、J1.p1=(7.62,1.27)，
  与独立手算逐字吻合。
- consistency：同 id 多 ticket 取大者（x=500 mil=12.7 mm），空载荷删除项不出现。

**测试结果**：
- `python3 tests/run_tests.py` → **14/14 通过**
- `python3 tests/test_eprj3.py` → **48/48 通过**（正常 12 + 一致性 7 + 边界 13 +
  异常 16；异常均断言具体异常类型，无裸 except 假绿）

---

## 六、后续可并行模块清单（精确到职责/依赖/输入输出/验收）

| # | 模块 | 职责 | 依赖（仅可向下） | 输入 → 输出 | 验收标准 |
|---|---|---|---|---|---|
| M1 | 真实回写器 `writers/real_cli.py`（本地） | 经 lceda-pro CLI/扩展 API 把 pending 变更真实写回 | L1 BoardIR、L2 writers 基类、mcp_client | `List[Change]`+工程路径 → `WriteResult(ok,dry_run=false)` | 继承 BoardWriter 签名不变；样例工程回写后可被同 reader 再解析且计数一致；失败显式 error 不静默；云端路径不触达 |
| M2 | 官方文档/Schema 持续同步 | 跟踪 easyeda-format-skill，补全 prim/schema，维护校验器版本 | 无（reference 区） | 官方更新 → 离线参考 + 版本注记 | 每次同步留 URL/commit；validate-source.js 可复跑；不进运行时依赖 |
| M3 | 工艺能力库 + M 维实化 | 用线宽/孔径/间距/环宽工艺规则替换 M 的满分占位 | L1、L3 scoring、geometry | BoardIR 几何字段 → 真实 M 分 + 扣分明细 | 新增规则纯函数可复现；边界用例全绿；移除"暂按满分占位"措辞；RI 可追溯 |
| M4 | 模型路由 + Critic 强化 | 多厂商 LLM 路由、红蓝独立模型、输出 JSON 校验与重试 | llm_client、scoring | 任务+上下文 → 结构化方案（校验通过） | 非法/越界方案被拒；确定性回退仍可跑；不污染解析评分；带 HITL 钩子 |
| M5 | MCP 治理/HITL 网关 | token 管理、工具白名单、人审审批、审计日志 | mcp_client、writers | 工具调用/Change → 审批结果+审计记录 | 未授权工具拒绝；HITL 拒绝即不执行；全链路可追溯；token 缺失显式报错 |
| M6 | 专家能力深化（13 个） | 把各专家 metrics 接 M3 工艺库与真实几何，提升 proposal 置信度 | L1、L3、experts 基类 | BoardIR+context → 更准 ExpertResult | 每专家新增可复现单测；status 仅在真占位时标 placeholder；不破坏 run_wishful 计数 |
| M7 | 批量工程评估/激活闭环 | 批量 discover→RI 分档→提质→激活看板，验证 4.3 万存量叙事 | L2–L5 全部 | 工程目录集 → 分档/激活报告 | 摘要级可跑不依赖批量 BOM；数字由真实计算得出；含端到端集成测试 |
| M8 | 公开真实样本回归库 | 收集可公开的真实 eprj3/epcb2 工程做回归（替代合成夹具的补充） | readers、validate-source.js | 真实工程 → 固定期望断言 | 每个样本来源可溯、授权清晰；reader 计数与官方校验双对齐；不得伪造 |
| M9 | 来源/文档核验（原新华社链接 404 项） | ~~重新落地新华社可访问链接~~ **已改为删除引用闭环**：新闻媒体类佐证全部移除，持续核验全部对外 URL | 无（文档区） | 句子级删除新闻引用 → 重跑测试 → 重新打包 | **已闭环**：文档新闻关键词 0 命中；技术/学术引用完好；README 真实/占位分表保持不混列 |

**并行约束**：M1/M5 为本地端（需编辑器/CLI/授权），其余可云端并行；所有模块合并前
须满足 ARCHITECTURE.md §9 测试准入（两套件全绿、异常断言具体类型、夹具经官方校验）。

---

## 七、交付物路径（绝对路径）

- 统一工程根：`/home/user/artifacts/chiprevive_cloud/`
- 架构契约：`/home/user/artifacts/chiprevive_cloud/ARCHITECTURE.md`
- 本报告：`/home/user/artifacts/chiprevive_cloud/CLOUD_DELIVERY_REPORT.md`
- 备份（工程内只读快照）：`/home/user/artifacts/chiprevive_cloud/_backup/`
- 改动前完整备份（工程外，可回滚）：`/home/user/artifacts/chiprevive_cloud_backup_before_news_removal_20261228.tar.gz`
- 真实 reader：`/home/user/artifacts/chiprevive_cloud/src/readers/eprj3_reader.py`
- 测试：`tests/run_tests.py`（14/14）、`tests/test_eprj3.py`（48/48）

**未竟事项（如实声明）**：原新华社文章 URL 404 问题已通过**删除全部新闻媒体类
引用**闭环（M9），不再需要替换链接；P0 范围全部完成并实测通过。

---

## 八、新闻媒体引用删除闭环（2026-12-28）

**背景**：本工程用于构建 multi-agent 应用，结论由确定性计算与技术/学术依据支撑，
不需要新闻佐证；且原 M9 新华社链接实测 404。本轮按用户要求对新闻媒体类外部引用
做句子级干净删除，**代码零改动，仅改 3 个 Markdown 文档**。

### 8.1 删除清单（句子级，删除后上下文通顺、无悬空引用/编号断裂）

| # | 文件 · 位置 | 删除内容 | 衔接处理 |
|---|---|---|---|
| 1 | `SYSTEM_DESIGN.md` §1.2（原第 35 行） | 新华社《经济参考报》2026-12-28《AI融入"工作流" 电子硬件创新再提速》整句报道引用，含 404 URL `http://jjckb.xinhuanet.com/20261228/46f268b9f00b444885f41781a4a59232/c.html` | 后半句承接上一段商业闭环，改写为"芯活补的是这条商业闭环里缺失的判断环节：……"，指代明确、语句完整 |
| 2 | `CLOUD_DELIVERY_REPORT.md` 第二节（原第 37–43 行） | 原第 3 条"新华社来源"核查项（含 404 说明、人民日报查无实据备注、替换链接要求） | 标题"三大事实"改"两大事实"，保留 1/2 条编号连续；原位置留指引注记指向本节 |
| 3 | `ARCHITECTURE.md` §1 第 4 条（原第 19 行） | 原则性措辞中的"报道"类别词 | 改为"任何对外事实（论文、官方文档、扩展）须有可访问 URL"，规则含义不变 |
| 4 | `CLOUD_DELIVERY_REPORT.md` M9 行、第七节未竟事项 | "重新落地新华社可访问链接 / 需本机复核替换"等过时表述 | 统一标记为"已通过删除引用闭环"，即本闭环 |

**其他媒体排查**：全工程另检索报纸、门户、记者、采访、传媒、人民日报、xinhuanet、
jjckb 等关键词，除上述外**无其他新闻媒体类佐证**；本工程未设独立新闻来源清单，
无清单条目编号需要修正。

### 8.2 保留的技术与学术依据（逐项核对完好，未误删）

| 类别 | 具体内容 | 位置 |
|---|---|---|
| 学术论文 | DeepPCB（arXiv:2612.22897），31%/97% 量化结论及准确链接 | SYSTEM_DESIGN §6.7、competitor_verification、本报告第二节 |
| 官方格式文档 | 嘉立创 eprj3/格式参考离线副本：SKILL.md、prim/、schema/、documents_*.md、examples/ | `reference/format_skill/` |
| 官方校验器 | Node 零依赖 `validate-source.js`（夹具 ok=true 交叉验证） | `reference/format_skill/` |
| 官方扩展广场 | jlc-ext.com（50 个扩展盘点，差异化依据） | 本报告第二节、competitor_verification |
| 官方端点/数据源 | `agent.szlcsc.com/mcp`、`passport.jlc.com`、`oshwhub.com`、官方 sitemap | src/、scripts/、README、HANDOFF |
| 开源工程/数据集/数据手册 | KiCad 真实样本、sample_5.jsonl、vishay/diodes/reichelt 等 datasheet 链接 | data/ |

**拿不准项**：无。本轮全部命中均已明确归类，不存在"疑似新闻但暂保留"的条目。

### 8.3 验证与打包

- 离线测试实跑：基线 **14/14**、eprj3 专项 **48/48**，全绿；异常用例仍断言具体
  异常类型，无裸 except 假绿。
- 引用性命中清零：404 URL、报道标题作为佐证的引用在当前工程文档中 **0 命中**；
  本节及 M9 行中出现的相关词汇属任务要求的**闭环变更说明**，非外部引用。
- 交付 zip 排除 `.git/`、`__pycache__/`、`_backup/`。其中 `_backup/` 为上一棒
  建立的**只读历史快照**（v2 原始 zip + workbuddy 全目录），按"留痕不改写"原则
  保留原貌、不打入交付包；工程外另存改动前完整备份，可随时回滚：
  - `/home/user/artifacts/chiprevive_cloud_backup_before_news_removal_20261228.tar.gz`
  - `/home/user/artifacts/_task_backup/chiprevive_cloud_pre_news_removal/`

---

## 九、工作树清理与文档对齐后记（2026-12-28）

本报告第一至八节为历史交付留痕；当日追加完成"零瑕疵"工作树清理，现状以本节为准：

1. **杂物移出**：`_backup/`（含历史新闻引用只读快照与旧 NotImplementedError 桩）与
   `.git/` 已移出交付工作树，工程外留存于
   `/home/user/artifacts/chiprevive_cloud_moved_out_20261228/{_backup,git}`；
   全部 `__pycache__/` 已清除。完整可回滚整树备份：
   `/home/user/artifacts/chiprevive_cloud_full_rollback_20261228.tar.gz`。
2. **文档对齐**：README / HANDOFF / SYSTEM_DESIGN / ARCHITECTURE 中过期的
   "13/13、待实现、reader 雏形"等表述与编号断裂已全部修正为当前真实状态
   （14/14、48/48、真实解析器），并补齐 eprj3/、writers/ 等目录引用。
3. **清理后验证**：`PYTHONDONTWRITEBYTECODE=1` 下基线 14/14、eprj3 专项 48/48
   仍全绿，官方 validate-source.js 夹具全部 ok=true，端到端输出与已提交报告
   逐字节一致，代码功能零影响。
4. 后续待实现的大模块（真实 Writer、MCP 治理/HITL、多 Agent 编排、本机部署交接）
   见同目录《零瑕疵交付盘点与 backlog》报告。
