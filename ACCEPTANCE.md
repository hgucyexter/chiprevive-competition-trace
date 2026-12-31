# ChipRevive 目标验收表

- **项目**：ChipRevive（芯活）—— 开源工程可复刻性评估与逆向提质智能体
- **参赛赛道**：AI Agent 赛道（独立 Agent / Workflow：多 Agent DAG + 独立 Critic + HITL + 真实大模型 + 真实供应链 MCP）
- **统一参赛话题**：`#嘉立创EDA AI生态热身赛`
- **验收口径版本**：v1.6（2026-12-30）；仓库归档日：2026-12-31
- **验收原则**：下表每一行结果都能用仓库内命令复算，或能在 `evidence/` 中找到原始实测记录；未达成项与限制单列在 B 节，不混入达成项，不写目标值冒充实测。

---

## A. 立项目标逐项验收

| 编号 | 立项目标（承诺做什么） | 验收标准（可验证） | 实测结果 | 证据（仓库内路径） | 复现命令 | 结论 |
|---|---|---|---|---|---|---|
| **G1** | **可复刻性评估**：读入真实 EDA 工程，输出可复刻性指数 RI（D 25 / S 35 / M 25 / C 15）、三档结论与卡点诊断 | 真实样例解析成功；RI 四维逐项可复算；C 扣分有明细；诊断可见 | `pic_programmer.kicad_pcb` → 63 器件 / 111 网络 / 3 层板；终态 RI **98.0** = D25 + S35.0 + M25.0 + C13（3 层板 +2 门槛）；未批准态 RI 62.4 / 87.4（S=24.4）。逐维复算表 4 行与原始 JSON 逐项相等 | `evidence/real_api/20261230_195509_pic_programmer.json`（`initial`/`final.sub`）；`docs/00_PROJECT_STATUS.md` §5.2.1、§5.2.2 | `python cases/run_cases.py`（案例 1/3/4）；真 API 见案例 5 | **达成** |
| **G2** | **文档逆向补全**：从网表/BOM 与真实大模型反推工程文档并真实落盘，事实可核验 | ≥4 类生产文档真实正文落盘且通过 `fact_check`（`DOC_FACT_MISMATCH=0`）；制造文件不得为占位满分 | **5/5 落盘**：`README.md` 1,302 B、`BOM.md` 5,349 B、`FAB.md` 1,254 B、`ASSEMBLY.md` 2,838 B、`TEST.md` 5,391 B；v1.6 新增 `FAB.md`（制板参数 + 四类实测几何检验），无正文时 D 实得 20.0 | `evidence/real_api/docs_20261230_195449/`；`docs/00_PROJECT_STATUS.md` §5.2.2；`docs/CHANGELOG.md` v1.6 | `python cases/run_cases.py`（案例 1 含 V16-1…V16-6）；真 API 案例 5 | **达成** |
| **G3** | **真实供应链**：接入立创商城 MCP，逐件实时查料，禁止用器件值猜料号 | 真实 MCP 校准 + 逐件查询；状态严格 `instock/alt/unknown/eol=0`；56/56 BOM 采购件现货；非采购件排除并披露 | 56/56 实时 `instock`，S=35.0（`35×56/56`）；sidecar 真核对 39 + 指挥端显式审批 17 = 56；7 个安装孔/焊盘跳线为非采购件排除；未批准态 39/56→24.4 可复现；`UNRESOLVED_NO_PARTNO=7`（仅非采购件） | `evidence/real_api/20261230_195509_pic_programmer.json`（`supply_map`、`partno`、`diagnostics`）；`evidence/approval_off/`；`evidence/partno/` | 真 API 案例 5；未批准对照见 `docs/00_PROJECT_STATUS.md` §5.2.1 | **达成** |
| **G4** | **多 Agent 工作流与专家矩阵**：13 个专家按 5 阶段 DAG 运行，可执行几何提案须经独立 Critic + 校验 + HITL | 许愿模式 13 专家全部产出；DAG 5 层；几何提案默认拒绝、显式批准后仅写内存 IR（不物化 `.eprj3`）、真实样例不虚增 RI | 许愿模式：`expert_count=13`、`stages=['design','simulate','layout','review','transform']`、`n_critical=1 / n_warning=4`、RI 兜底 38.0；几何提案两态：默认 `safety_default:auto_deny`（`writes=0`、trace 含 `denied:`）vs `--approve-geometry` 后 `IR_GEOMETRY_APPLIED:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm`、`writes=1`、RI 仍 38.0 | `tests/test_v13.py` V13-1…V13-15；`src/multiagent/`、`src/experts/` | `python cases/run_cases.py`（案例 2 两态 + 案例 3） | **达成** |
| **G5** | **安全护栏与真实回写门控**：独立 Critic 结构化裁决、HITL 审批、写操作不越权、不自动下单/付费 | 独立 Critic 角色生效；写操作先 Critic 再 HITL；真实回写须 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`；无凭证/未批准一律拒绝 | 报告 `refinement.critic_independent=True`；桌面真跑 Critic 拒绝 2 条提案（`CRITIC_REJECTED_CHANGE=2`）；**2026-12-31 真实回写实测**：`approved=False` 抛 `PermissionError` 拒绝；`approved=True` 经原理图 Source API 写入审阅注记 `primitiveId=39f029dee48a47fc`，`persist ready=true`、`consistent=true`，落盘 `P1.esch2` 含该 id，官方校验 0 error；PCB 画布回写仍未打通 | `evidence/real_api/20261230_195509_pic_programmer.json`（`refinement`、`diagnostics`）；`evidence/real_writeback/`；`desktop/app/backend.py::real_eda_writeback`（已修复等待屏障调用）；`tests/test_multiagent.py`、`tests/test_real_writer.py` | `python cases/run_cases.py`（案例 1 覆盖）；真回写见 `evidence/real_writeback/README.md` | **达成（原理图通道）** |
| **G6** | **可制造性 M 维**：按板厂工艺能力对实测几何打分，杜绝缺类归一化白拿满分 | 四类实测样本齐备、无违规；固定分母 25 + `coverage`；只读工艺快照四档 `page_exact`；篡改/损坏回退内置 | 四类实测：线宽 370 样本 min 0.35mm、间距 157 样本 min 0.64mm、钻孔 251 样本 min 0.60mm、PTH 环宽 244 样本 min 0.275mm，零违规，`coverage=1.0`，M=25.0；快照 `sha256_verified`（`5405c818…9bea`）；6 类篡改全部拒绝回退 | `evidence/real_api/20261230_195509_pic_programmer.json`（`final.sub.M`、`capability_snapshot`）；`cloud/src/process_capability/capabilities_snapshot.json`；`tests/test_v15.py` | `python cases/run_cases.py`（案例 1 含 V15 20 项）；真 API 案例 5 | **达成** |
| **G7** | **D30 载流/阻抗联立（一阶）**：IPC-2152 矩阵 + 叠层阻抗联立，给共同可行线宽或如实报冲突 | 8 组矩阵单调；载流/阻抗可行与冲突两态可复现；所有经验系数标 `assumed=True`，不冒充板厂认证 | `ipc2152_full_matrix()` 8 组（1oz/2oz × 外层/内层 × 1-2L/4L+）；`solve_stackup_constraints()` 两态测试通过；专家层对照原文极限校核，超限记 `D30-01`；系数显式 `assumed=True` | `tests/test_v15.py`；`cloud/src/solver.py`；`docs/00_PROJECT_STATUS.md` §4、边界 9 | `python cases/run_cases.py`（案例 1 覆盖 V15 矩阵与联立断言） | **达成（一阶）** |
| **G8** | **可复现性与质量护栏**：离线可跑、确定性、反假绿 | 离线全量 15 套件 298/298；连续两次逐字节一致；变异 10/10 KILLED；Node 2 夹具 0 error/0 warning；零第三方依赖；≥3 个可运行案例 | 主线与桌面各 15 套件 **298/298**，两遍逐字节一致；变异 **10/10 KILLED**；Node **0 error / 0 warning**；卫生扫描 0 命中；**4 个离线案例 16s 全过** + 1 个真 API 案例 | `docs/TEST_CASES.md`；`cases/`；`docs/00_PROJECT_STATUS.md` §5.1 | `python cases/run_cases.py`；`python cloud/tests/mutation_test.py` | **达成** |
| **G9** | **云端工程 + 桌面真应用**：一套引擎两种交付，桌面真实调用 API 不出假画面 | 桌面真应用真实调用 DeepSeek + 立创 MCP，真实落盘报告与文档；`lceda-pro` 未连通时明确标黄不可回写 | 桌面 `D:\ChipRevive\ChipRevive.exe`（C 启动器 + tkinter GUI + `app/backend.py`）；真 API 端到端：`real_api={'llm': True, 'lcsc': True}`、RI **73.0→98.0**、5 文档落盘、56/56 现货；仓库收录 `desktop/` 全套源码 | `desktop/`；`evidence/real_api/`；`docs/00_PROJECT_STATUS.md` §2、§5.2 | `python cases/case5_real_api.py`（Windows + 自备凭证） | **达成** |
| **G10** | **模型接入与兼容性（赛事加分项）**：同版本、同样例实测多个厂商，每家注明模型名/版本 + 样例 + 预期 + 命令 | 至少验证 1 家厂商；只计实测通过；同厂商不重复计 | **已验证 1 家**：DeepSeek `deepseek-chat`（OpenAI 兼容 API，2026-12-30 实测 `real_api.llm=True`，`is_fallback=False`）。接入层对任意 OpenAI 兼容厂商可配置，但未实测的厂商**不计数、不宣称** | `docs/MODEL_VERIFICATION.md`；`evidence/real_api/20261230_195509_pic_programmer.json` | `python cases/case5_real_api.py`（环境变量切厂商即可复验） | **达成基线（1 家）；多厂商加分待扩展** |
| **G11** | **真复刻（v1.7 手工规格 + v1.8 智能体链路）**：用芯活在嘉立创EDA 里把旧工程重造一块板并验证等价 | 新建 lceda-pro 工程；真实料号（立创编号解析）；网表逐引脚等价；DRC 0 违规；官方 format validate 0 error | **双路径 REPRO_OK**：v1.7 手工规格路径（3 器件/6 引脚/3 网络网表 100% 等价、布局布线 3/3、DRC **0 违规**、SCH/PCB 校验 **0 error**、重开复核通过）；v1.8 `WishfulReproAgent` 智能体链路（2027-01-01）自然语言许愿 → LLM 规划 1 轮通过 → 真 MCP 现货核验 + 真系统库核验 → 独立 Critic 批准 → HITL → 几何求解器自动连线 3/3 全 auto → 网表 0 差异 → PCB 导入 3 器件 → 布局/布线 3/3 → 校验 0 error → 重开复核网表 0 差异 + **DRC 0 违规**，全程 4 分 55 秒 | v1.7：evidence/repro_board/、cloud/scripts/repro_board.py、cloud/tests/test_v17.py；v1.8：evidence/wishful_agent/（报告/日志/复刻工程/披露）、cloud/src/wishful_repro.py、cloud/tests/test_v18.py | v1.7：python cloud/scripts/repro_board.py --source cloud/data/samples/demo_sensor.eprj3 --spec cloud/data/samples/demo_sensor.repro.json；v1.8：python cloud/src/wishful_repro.py --wish "<自然语言>" --source cloud/data/samples/demo_sensor.eprj3 --approve-repro --name "<新工程名>" | **达成（小型单页板；上游问题修复与画布渲染边界已披露）** |

**A 节结论**：G1–G9、G11 全部达成（G11 达成口径升级为 v1.7 手工规格 + v1.8 智能体链路双路径 REPRO_OK）；G10 达到「至少验证一家厂商」的基线要求（1 家实测通过），多厂商兼容性加分项未虚报。

---

## B. 未达成项、限制与如实披露（不计入达成）

| 编号 | 限制 / 未达成项 | 真实情况 | 影响与口径 | 证据位置 |
|---|---|---|---|---|
| **L1** | 制造文件实体：不生成 Gerber/Excellon | `FAB.md` 是制板参数 + 四类实测几何检验清单，**不是**光绘/钻孔实体文件，须由 EDA 导出 | 按严格「必须产出 Gerber 实体」口径复核时应扣 D 维制造文件 5 分 → D=20.0、终态 RI=**93.0**（未批准 final=82.4）；不伪装已生成 | `docs/00_PROJECT_STATUS.md` 边界 10 |
| **L2** | lceda-pro **PCB 画布**回写未打通 | V4.1.140 PCB 保存产物与行式 codec 不兼容（缺 `display`，且破坏行分隔符）；**原理图 Source API 已实测真实回写成功（2026-12-31，见 `evidence/real_writeback/`）** | 不宣称 PCB 画布真实回写可用；原理图回写仍需 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True` 双门控 | `docs/00_PROJECT_STATUS.md` 边界 4；`evidence/real_writeback/` |
| **L3** | D30 为一阶经验模型，非板厂认证 | 散热/耦合系数为经验假设，全部标 `assumed=True`；未做场求解/实测阻抗条 | 高速/大电流板须以场求解器与板厂阻抗条/热仿真复核；不冒充认证结论 | `docs/00_PROJECT_STATUS.md` 边界 9 |
| **L4** | 无料号不臆造 | 17 条原无确定型号器件仅在指挥端显式审批（`approved_by + reason + 真实现货`）后注入；未批准态 S=24.4 | 未批准时 RI 只能到 87.4（final），这是诚实口径，不是缺陷 | `docs/00_PROJECT_STATUS.md` §5.2.1、§5.3 |
| **L5** | 真 LLM 输出非逐字节一致 | 真实 DeepSeek 输出随调用波动；确定性验收统一在凭证隔离（清除全部密钥环境变量）下进行 | 真 API 结果单独用 `real_api={'llm': True, 'lcsc': True}` 标注；离线案例 1–4 不依赖任何凭证且确定性可复现 | `docs/00_PROJECT_STATUS.md` 边界 2、6 |
| **L6** | 多模型兼容性仅实测 1 家 | 已实测 DeepSeek `deepseek-chat`；其余厂商仅具备接口兼容能力，未实测 | 按赛事计数规则只算 1 家，不把"兼容接口"写成"已验证" | `docs/MODEL_VERIFICATION.md` |
| **L7** | **PCB 画布回写**未在演示中执行；原理图回写已执行 | 原理图 Source API 已在探针副本上真实回写成功（2026-12-31，`evidence/real_writeback/`）；PCB 画布回写仍未打通，未执行也不宣称可用；全程不自动改用户原始工程、不自动下单/付费 | 写路径：原理图通道路实测通过（批准/拒绝两态），PCB 画布通道如实标注不可用；探针工程为副本，原始样例未动 | `evidence/real_writeback/`；`docs/00_PROJECT_STATUS.md` 边界 4 |
| **L8** | **智能体链路复刻的三项上游边界**（已查明并修复，修复后 REPRO_OK） | ① lceda-pro CLI `invoke` 回执 120s 预算必超时但 JS 实际完成导入 → 改以编辑器 PCB 真实器件数轮询判定（`editor_state_polled` 如实标注）；② `lc.cli("stop")` 不杀 Electron 进程树，多轮失败后脏主进程挂死项目数据 API → 复跑前 taskkill 全杀；③ 冷启动后立即打开新工程 render 偶发未就绪 → JS_ENSURE 4 次重试 + 弹窗兜底。另：编辑器仅 `getCurrentRenderedAreaImage` 一条图像通道，**画布截图需窗口真实前台**（被完全遮挡时 Electron 暂停渲染返回静止黑帧；GUI 场景与演示视频为真实前台画面） | 判定以工程文件与编辑器 API 读数为准，不依赖 CLI 回执；证据目录不含 v39 画布截图，渲染边界如实披露、不冒充截图 | `evidence/wishful_agent/README.md`；`cloud/scripts/repro_board.py`（`_poll_pcb_components`/`_win_click_confirm`） |

---

## C. 验收方法（评委可复算）

1. **离线零凭证复算**（Python 3.11+，零第三方依赖，任意系统）：
   ```bash
   python cases/run_cases.py
   ```
   预期：案例 1–4 全部 `[PASS]`，退出码 0（约 16 秒）。
2. **逐维复算 RI**：读取 `evidence/real_api/20261230_195509_pic_programmer.json` 的 `initial` / `final` 与 `sub` 字段，`25 + 35.0 + 25.0 + 13 = 98.0`；未批准态读取 `evidence/approval_off/20261230_180142_pic_programmer.json`：`initial 62.4`（0+24.4+25+13）、`final 87.4`（25+24.4+25+13）。
3. **校验和核对**：在仓库根目录执行 `sha256sum -c evidence/SHA256SUMS.txt`（53 项全部 OK）。
4. **真 API 复验**（可选，需自备凭证）：按 `docs/MODEL_VERIFICATION.md` 配置环境变量后运行 `python cases/case5_real_api.py`。
5. **核对开发记录**：`git log --reverse --date=short --format="%h %ad %s"`，逐提交内容与 `docs/DEV_RECORD.md` 对应。

---

*统一参赛话题：`#嘉立创EDA AI生态热身赛`*
