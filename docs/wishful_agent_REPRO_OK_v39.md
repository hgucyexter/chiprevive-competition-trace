# 许愿式智能体复刻 · 端到端 REPRO_OK（v39）

**时间**：2027-01-01 00:12:33 → 00:17:28（全程 4 分 55 秒）
**结论**：芯活内部智能体（WishfulReproAgent）接到一句自然语言许愿后，**自主**完成了从规划到成板的全部工程动作，端到端 **REPRO_OK**。

---

## 一、智能体链路（每一环都是真实调用）

| 环节 | 实测结果 |
|---|---|
| 许愿输入 | "把 demo_sensor 电压分压小板复刻成可直接打样采购的最小板：R1/R2 用 0603 10kΩ 立创现货电阻，J1 用 2.54mm 1x2 排针，保持 VCC/SIG/GND 三网络不变" |
| LLM 规划 | `deepseek-chat`（role=`wishful_planner`），**1 轮通过**，`is_fallback=false`（非兜底） |
| 供应链核验 | 真立创 MCP（OAuth 2.0 + PKCE）：`C25804=instock`、`C124375=instock` |
| 系统库核验 | 嘉立创 EDA `getByLcscIds`：真封装 `0603WAF1002T5E`（0603 10kΩ ±1%）、`HDR-M_2.54_1x2P` |
| 独立 Critic | role=`independent_critic`，**approved=true**，5 条证据（网表一致/选型匹配/安全边界/布局合理/表述无误） |
| HITL | `--approve-repro` 显式批准（默认 AutoDeny 拒绝） |
| 自动连线 | 几何求解器按 `sch_SourcePin.getGeometry` 真实引脚坐标 + 源网表自动综合，**3/3 条导线全部 auto=true**（无人工坐标） |

## 二、执行器 9 步（编辑器内真实操作）

1. 读源工程：器件 3、引脚 6、网络 3
2. 新建嘉立创 EDA 工程：`ChipRevive 许愿式复刻板 v39`
3. 打开工程：Schematic1/P1 + PCB1
4. 系统库放件 **3/3**（R1/R2=C25804、J1=C124375，均取得 primitiveId）+ 自动连线 **3/3**
5. 编辑器网表 vs 源网表逐引脚比对：**3/3 器件、6/6 引脚、3/3 网络，差异 0**
6. PCB 导入 3 器件 → 板框 600×400 mil → 自动布局 **3/3**（6.4s）→ 自动布线 **3/3** 网络（5.0s，5 段走线）→ 保存成功
7. schema 补齐（sch 4 类 / pcb 7 类字段）→ 官方 `format validate`：SCH **0 error** / PCB **0 error**
8. 关闭后重开复核：网表再比对 **差异 0**；PCB 3 器件 / 5 走线
9. **严格 DRC：passed，0 违规，0 失败项**

## 三、本轮攻坚修复的 3 项上游问题（v36→v39）

1. **CLI 回执 120s 必超时，但导入实际完成**：层警告弹窗被自动点掉后 JS 在编辑器内继续跑完导入，CLI 等待循环却超时放弃回执 → 新增 `_poll_pcb_components`，**以编辑器 PCB 真实器件数判定导入是否完成**（报告如实标注 `editor_state_polled`，不冒充正常回执）。
2. **`lc.cli("stop")` 不杀 Electron 进程树**：多轮失败后进程堆积（实测残留 5 个，含挂死 render），脏主进程让 `getCurrentProjectInfo` 挂死 → 复跑前 `taskkill /F /IM lceda-pro.exe` 全杀（v39 一把过验证根因）。
3. **冷启动后立即打开新工程 render 偶发未就绪**：同步 invoke 120s 超时 → `JS_ENSURE` 加 4 次重试 + 弹窗兜底，单次预算降 60s 快速失败。

另：离线护栏固化边界 6（`tests/run_all.py` 自动清除 `LCSC_MCP_TOKEN`/`LLM_API_KEY`），全量护栏 **16 套件 309/309**。

## 四、如实披露

- 画布截图：编辑器仅 `getCurrentRenderedAreaImage` 一条图像通道（原型链枚举确认无 export/screenshot API）；窗口被其他应用完全遮挡时 Electron 暂停渲染返回静止黑帧，截图需窗口真实前台（GUI 场景与演示视频为真实前台画面）。工程数据以文件与 API 读数为准。
- 范围：小型单页板（3 器件/3 网络）；布局布线用 lceda-pro 内置自动引擎；复刻工程不含 Gerber。

## 五、证据位置

- 本机报告：`.workbuddy/repro/wishful_run10.json`（副本 `run_v39_repro_ok.json` 同目录）
- 复刻工程：`D:\迁移\文档\LCEDA-Pro\projects\ChipRevive 许愿式复刻板 v39.eprj3`
- 赛事留痕（已推送 GitHub `3dcda4a`）：`chiprevive-competition-trace/evidence/wishful_agent/`（报告 JSON、日志、复刻工程、披露说明、SHA256）
