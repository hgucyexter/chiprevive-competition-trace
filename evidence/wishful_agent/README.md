# 许愿式智能体复刻证据（v1.8 · WishfulReproAgent）

本目录是**智能体链路**（LLM 自主规划 → 核验 → 独立 Critic → HITL → 执行器）端到端
复刻 `demo_sensor` 的完整 REPRO_OK 证据，与 v1.7 手工规格路径（`evidence/repro_board/`）
是两条独立路径，未混用口径。

## 证据清单

| 文件 | 内容 |
|---|---|
| `plan_approved.json` | 早期轮次（v31）：智能体规划 + 独立 Critic 批准快照 |
| `run_netlist_zero_diff.json` / `run.log` | 早期轮次：网表逐引脚零差异证据 |
| `run_v34_netlist_zero_diff.json` / `run_v34.log` | v34：网表零差异 + PCB 导入推进到第 6 步 |
| `run_v39_repro_ok.json` | **v39 完整 REPRO_OK**：规划/Critic/核验/放件/连线/网表/PCB 全链 |
| `run_v39.log` | v39 运行日志（9 步全程） |
| `repro_v39.eprj3/` | **v39 复刻工程实体**（嘉立创 EDA 专业版工程目录） |

## v39 REPRO_OK 关键数据（2027-01-01 00:12:33 → 00:17:28，全程 4 分 55 秒）

- 规划：`llm:wishful_planner:deepseek-chat`，1 轮通过，`is_fallback=false`
- 独立 Critic：`role=independent_critic`，`approved=true`，5 条证据
- 真立创 MCP 现货核验：`C25804=instock`、`C124375=instock`
- 真系统库核验：`0603WAF1002T5E`（0603 10kΩ ±1%）、`HDR-M_2.54_1x2P`
- 放件 3/3（R1/R2/J1 均取得 primitiveId）；导线 3/3 全部 `auto=true`
  （几何求解器按 `sch_SourcePin.getGeometry` 真实引脚坐标 + 源网表自动连线）
- 编辑器网表 vs 源工程网表：3 器件 / 6 引脚 / 3 网络，**差异 0**
- PCB 导入：`componentCount=3`；板框 600×400 mil；自动布局 3/3（6.4s）；
  自动布线 3/3 网络（5.0s）；`saved=true`
- schema 补齐（sch 4 类 / pcb 7 类字段）→ 官方 `format validate`：SCH 0 error / PCB 0 error
- **重开复核**：网表再比对差异 0；PCB 3 器件 / 5 走线；**DRC passed 0 违规**

## 如实披露的边界（v39 攻坚中确认的上游问题与修复）

1. **CLI invoke 回执不可信（120s 必超时）**：`importChanges` 的层警告弹窗被自动
   点掉后，JS 在 render 里继续完成导入（实测 PCB 器件数=3），但 CLI 等待循环在
   120s 预算耗尽后放弃回执（`REQUEST_TIMEOUT / result will be discarded`）。
   修复：`_poll_pcb_components` 以编辑器 PCB 真实器件数判定导入是否完成
   （`receipt=editor_state_polled`，报告里如实标注，不冒充 CLI 正常回执）。
2. **`lc.cli("stop")` 不杀 Electron 进程树**：多轮失败后进程堆积（实测残留 5 个，
   含挂死 render），脏主进程让 `getCurrentProjectInfo` 等项目数据 API 挂死。
   修复：复跑前 `taskkill /F /IM lceda-pro.exe` 全杀（v39 一把过验证根因）。
3. **JS_ENSURE 挂死重试**：冷启动后立即打开刚落盘的工程时 render 偶发未就绪，
   同步 invoke 120s 超时；已加 4 次重试 + 弹窗兜底，单次预算降为 60s 快速失败。
4. **画布截图通道**：编辑器 API 层面仅 `getCurrentRenderedAreaImage` 一条图像通道
   （原型链枚举 editor 25 / pcbDoc 37 / schDoc 14 个方法确认无 export/screenshot）。
   窗口被其他应用完全遮挡时 Electron 暂停画布渲染，该通道返回静止黑帧
   （TOPMOST、前台化点击均不恢复）；窗口真实前台时可用（GUI 实测与演示视频有真实画面）。
   本目录因此不含 v39 画布截图，**渲染数据以工程文件与 API 读数为准**。
5. **离线护栏凭证隔离（边界 6）固化**：`tests/run_all.py` 现在自动清除
   `LCSC_MCP_TOKEN`/`LLM_API_KEY`，护栏不随启动环境漂移；16 套件 309/309。
