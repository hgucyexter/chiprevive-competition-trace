ChipRevive 桌面版（开源部署说明）
==================================

启动方式：双击本目录的 ChipRevive.exe（或 ChipRevive.cmd）
部署方式：本目录可整体拷贝到任意位置；ChipRevive.exe 会以自身所在目录为应用根，
          自动定位同层的 app\gui.py 并启动。无需安装器、不写注册表、不建启动项。

Python 要求（GUI 需要 tkinter）：
  - 启动器自动按以下顺序探测解释器：
      1) 环境变量 CHIPREVIVE_PYTHON（可显式指定，如 pythonw.exe 全路径）；
      2) %LOCALAPPDATA%\Programs\Python\Python3xx\pythonw.exe（312/311/313/310）；
      3) 同目录 python.exe；4) PATH 中的 pythonw.exe / python.exe。
  - 推荐安装官方 CPython 3.10–3.13 任一含 tkinter 版本。
    注意：精简发行版可能不带 tkinter，会启动失败并弹窗提示。
  - 启动器源码：app\launcher.c（MinGW 编译：gcc -municode -O2 -o ChipRevive.exe app/launcher.c -mwindows）

真实能力（不使用 Mock / 假进度 / 假评分）：
  1. LLM 文档补全与提质：OpenAI 兼容接口，读取当前用户环境变量
     LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（实测验证：DeepSeek deepseek-chat）。
  2. 立创商城真实查料：直连 https://agent.szlcsc.com/mcp，OAuth token 读自
     %LOCALAPPDATA%\ChipRevive\lcsc_oauth.json，过期自动用 refresh_token 续期；
     严格口径 instock / alt / unknown / eol=0，证据不足不臆断 EOL。
  3. RI 评分与诊断：core/ 引擎对真实工程解析结果逐维度计算，诊断事件完整保留。
  4. 真实 EDA：调用本机安装的嘉立创 EDA 专业版（lceda-pro）；真实回写必须满足
     lceda-pro 编辑器会话已连接 + 用户勾选 HITL 批准 + CHIPREVIVE_ALLOW_REAL_WRITE=1，
     否则绝不写入。
  5. 许愿式开发页签：输入一句自然语言愿望，内部智能体（WishfulReproAgent）完成
     规划 → 立创现货核验 → 系统库核验 → 独立 Critic → HITL 批准 → 自动连线成板，
     成板后预览框显示嘉立创 EDA 真实画布渲染图（官方 getCurrentRenderedAreaImage）。

目录说明：
  ChipRevive.exe        原生启动器（启动 pythonw GUI，无控制台窗口）
  ChipRevive.cmd        等效启动脚本（便于排查：可在控制台看到报错）
  app\gui.py            tkinter 三栏 IDE 界面（工程树 / 预览+功能页 / 报告侧栏）
  app\backend.py        真实 API 编排与报告生成
  app\realview.py       嘉立创 EDA 真实画布渲染图抓取（官方扩展 API 通道）
  core\                 ChipRevive 核心引擎（与 cloud/ 同源）
  adapters\             本机 lceda-pro runner 与立创 OAuth 直连工具
  scripts\ tests\       复刻执行器与桌面护栏（16 套件 309 项，与 cloud 同步）
  samples\ reference\   内置真实工程样例与参考工程
  data\                 运行时生成（报告/缓存/上次工程记录；见 data\README.md）

安全边界：
  - 不自动下单、不付费、不硬编码任何凭证（凭证走环境变量或 %LOCALAPPDATA% 用户缓存）；
  - 无凭证时界面明确显示「降级」，绝不把规则回退冒充真实 AI 调用；
  - 删除本目录即可卸载。
