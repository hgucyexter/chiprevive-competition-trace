ChipRevive 桌面版（D:\ChipRevive）
==================================

启动方式：双击 D:\ChipRevive\ChipRevive.exe（或 ChipRevive.cmd）
安装位置：D:\ChipRevive（全部程序、核心引擎、样例与报告均在本目录）

真实能力（不使用 Mock / 假进度 / 假评分）：
  1. LLM 文档补全与提质：OpenAI 兼容接口，读取当前用户环境变量
     LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（本机为 DeepSeek deepseek-chat）。
  2. 立创商城真实查料：直连 https://agent.szlcsc.com/mcp，OAuth token 读自
     %LOCALAPPDATA%\ChipRevive\lcsc_oauth.json，过期自动用 refresh_token 续期；
     严格口径 instock / alt / unknown / eol=0，证据不足不臆断 EOL。
  3. RI 评分与诊断：core/ 引擎对真实工程解析结果逐维度计算，诊断事件完整保留。
  4. 真实 EDA 回写：调用本机 C:\Program Files\lceda-pro\lceda-pro.exe；必须满足
     lceda-pro 编辑器会话已连接 + 用户勾选 HITL 批准，否则绝不写入。

目录说明：
  ChipRevive.exe        原生启动器（启动 pythonw GUI，无控制台窗口）
  app\gui.py            tkinter 界面
  app\backend.py        真实 API 编排与报告生成
  core\                 ChipRevive v1.1 核心引擎（143 项测试全绿版本）
  adapters\             本机 lceda-pro runner 与立创 OAuth 直连工具
  samples\              内置真实工程样例（.kicad_pcb / .eprj3）
  data\reports\         真实运行生成的 JSON 报告与 Markdown 摘要

安全边界：
  - 不自动下单、不付费、不硬编码任何凭证；
  - 无凭证时界面明确显示「降级」，绝不把规则回退冒充真实 AI 调用；
  - 删除本目录即可卸载（不修改系统注册表、不写启动项）。
