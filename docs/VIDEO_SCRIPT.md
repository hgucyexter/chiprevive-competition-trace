# 项目演示视频脚本与录制清单

> 赛事要求：项目演示视频（发布平台不限，评审期间可正常查看，不要求露脸或专业剪辑），须展示：
> ① 使用场景（目标用户、场景、要解决的问题）；② 操作演示（真实输入、操作过程和可核验结果，并演示条件变化或异常时如何处理）；③ 完成情况（对照立项目标说明已实现功能、现有限制及复现方法）。
> 视频发布话题/简介 **必须完整保留** `#嘉立创EDA AI生态热身赛`。
>
> 本文件是**录制脚本**；录制必须使用真实程序操作与真实结果，不得用剪辑伪造输出。

- 建议时长：3–5 分钟；分辨率 1080p；录屏 + 字幕/旁白即可；不露脸。
- 推荐工具：Windows 自带 `Win + G` 录屏，或 OBS Studio。
- 录制前：
  1. 准备真实凭证（`LLM_*` 为 DeepSeek `deepseek-chat`、立创 MCP 有效 token），**先关闭含密钥的终端窗口**，演示中切到配置文件时遮住 key；
  2. 删除 `desktop/data/reports/` 下旧输出（可选），演示"从零产生一份新报告"；
  3. 把浏览器打开到 GitHub 仓库 README 页（含参赛话题）。
- 视频简介模板（发布时复制，话题必须原样保留）：
  ```
  ChipRevive（芯活）——开源工程可复刻性评估与逆向提质智能体，AI Agent 赛道。
  真实接入 DeepSeek 与立创商城 MCP，读入真实 PCB 工程输出 RI 评分、生产文档与多 Agent 修复提案。
  仓库：<GitHub 仓库链接>
  #嘉立创EDA AI生态热身赛
  ```

---

## 分镜脚本

### 0:00–0:30 使用场景与要解决的问题（口播 + 字幕 + 工程文件画面）

- **画面**：`pic_programmer.kicad_pcb` 在编辑器/文本中打开（63 器件 / 111 网络 / 3 层板）。
- **口播/字幕**：
  - 目标用户：想复刻开源硬件的开发者、开源硬件作者、小批量打样团队。
  - 痛点：开源工程"看得见、做不出"——器件停产、料号缺失、文档不全、可制造性未知；DRC 只说能不能造，不告诉你**能不能复刻、怎么救活**。
  - ChipRevive 给三件事：① 可复刻性指数 RI（D 文档 25 / S 供应链 35 / M 可制造性 25 / C 复杂度 15）；② 真实大模型补全生产文档；③ 多 Agent 给出可审批的提质提案。

### 0:30–0:50 安装与启动（真实终端/桌面）

- **画面**：仓库目录 → 打开终端执行：
  ```bash
  python cases/run_cases.py
  ```
  展示案例汇总 4 个 `[PASS]`（离线 16 秒，**无需任何密钥**）。
- **口播**：Python 3.11+，零第三方依赖，`pip` 都不用装；然后双击 `desktop/ChipRevive.exe` 打开桌面真应用（或在终端运行案例 5 真 API 流程）。

### 0:50–2:20 操作演示：真实输入 → 真实 API → 可核验结果

- **画面 A（桌面 GUI）**：选择样例 `samples/pic_programmer.kicad_pcb`，点击「运行真实流水线」；日志逐行滚动，展示关键真实输出：
  - `工具校准：search_components / find_alternatives`
  - 56 条逐件 `instock`（真实立创 MCP 查询，可停 1–2 秒看清 `C... → instock`）
  - `LLM 模式：真实接口`（非规则回退）
  - `落盘文档 5 个`
  - `RI 73.0 → 98.0（可直接复刻）`
- **画面 B（打开落盘文件）**：打开报告目录 `desktop/data/reports/<时间戳>_pic_programmer_docs/`：
  - `README.md`：事实头「63 器件 · 111 网络 · 3 层板」；
  - `BOM.md`：63 行器件与真实立创编号；
  - `FAB.md`：制板参数 + 四类实测几何（线宽 370 处 min 0.35mm、间距 157 处 min 0.64mm、钻孔 251 处 min 0.60mm、PTH 环宽 244 处 min 0.275mm），并明确写明**不含 Gerber/Excellon 实体**；
  - 打开报告 JSON 的 `final.sub`：`D 25 / S 35.0 / M 25.0 / C 13 = 98.0`，逐项指一下。
- **口播**：强调 56/56 是逐件真实查料，不是预先写好的映射；5 个文档是真实 LLM 正文并通过事实自检落盘。

### 2:20–3:10 条件变化 / 异常处理演示（必须真实执行）

任选以下 2 个演示（推荐全做，每个 20 秒左右）：

1. **无凭证降级（诚实不伪造）**：终端运行案例 4：
   ```bash
   python cases/case4_supply_degradation.py
   ```
   画面显示：`查料状态: 降级（未配置 LCSC_MCP_TOKEN，供应链映射为空）`、`S=0.0`、诊断 `LCSC_SUPPLY_UNAVAILABLE`，终值 RI 63.0（D 25 / S 0 / M 25 / C 13）。
   口播：查不到就如实记 0，不编现货、不编 S 分。
2. **安全护栏默认拒绝 → 显式批准**：终端运行案例 2：
   ```bash
   python cases/case2_geometry_approval.py
   ```
   画面：默认 `safety_default:auto_deny`、trace `denied:电源网络 /pic_sockets/VCC_PIC 线宽 0.35→0.781mm`、`writes=0`；加 `--approve-geometry` 后 `IR_GEOMETRY_APPLIED`、`writes=1`，且**只改内存 IR，不物化 `.eprj3`**、真实样例 RI 仍 38.0 不虚增。
3. **（可选）未批准料号状态**：把 `samples/pic_programmer.lcsc_approval.json` 临时改名后再跑，展示 S=24.4、RI initial 62.4 / final 87.4，证明审批可撤销、无批准不臆造料号；恢复文件名。

### 3:10–3:50 完成情况对照目标验收表

- **画面**：打开 `ACCEPTANCE.md` 表格，逐项指 G1–G10；再打开终端：
  ```bash
  python cloud/tests/mutation_test.py
  ```
  展示 `10/10 KILLED`（反假绿）。
- **口播**：
  - 已实现：真实评估（RI 98.0）、真实供应链 56/56、真实 LLM 5 文档落盘、多 Agent 13 专家 + 独立 Critic + HITL、离线 14 套件 290/290、变异 10/10、4 个离线案例 + 1 个真 API 案例；
  - 现有限制（如实说）：`FAB.md` 不是 Gerber/Excellon 实体（严格口径 D=20、RI=93.0）；lceda-pro PCB 画布回写格式未打通（当前真实回写通道为原理图 Source API）；D30 为一阶经验模型（`assumed=True`）；多厂商兼容目前实测 1 家 DeepSeek `deepseek-chat`。

### 3:50–4:20 复现方法与结尾

- **画面**：GitHub 仓库首页 README（含 `#嘉立创EDA AI生态热身赛`）+ `docs/TEST_CASES.md`：
  - `python cases/run_cases.py`（离线 4 案例）
  - `python cases/case5_real_api.py`（配置 `LLM_*` 与 `LCSC_MCP_TOKEN` 后真 API）
  - `git log --oneline`（连续开发提交）
  - 报告路径：`evidence/real_api/20261230_195509_pic_programmer.json`
- **口播**：仓库公开，README 写清安装、运行命令和各案例预期结果；欢迎按 `docs/MODEL_VERIFICATION.md` 用同一样例复验其他厂商模型。
- **片尾字幕**：`#嘉立创EDA AI生态热身赛` + 仓库链接。

---

## 录制后检查清单

- [ ] 视频能正常播放、声音清晰（或有完整字幕）；
- [ ] 使用场景 / 操作演示 / 异常处理 / 完成情况 / 复现方法 五要素齐全；
- [ ] 所有画面均为真实运行结果，无剪辑拼接伪造输出；
- [ ] 视频标题或简介**完整保留** `#嘉立创EDA AI生态热身赛`；
- [ ] 视频链接填回本文件与根 `README.md` 的「功能演示视频」小节，并提交 commit；
- [ ] 视频在评审期间（至 2027-03-08 公示结束）保持可访问；不露脸、不泄露 API Key/token（录制前关闭含密钥终端窗口）。
