# 仓库结构详解与快速上手导航（REPO GUIDE）

> 本文件是 ChipRevive 开源仓库的**详版导航**，面向三类读者：赛事评委、想复现/二次开发的工程师、想直接用桌面程序的普通用户。
> 一句话项目：**ChipRevive（芯活）**——把"许愿式硬件开发"落在真实工具链上：自然语言许愿 → 真实 LLM 规划 → 真实立创商城查料 → 在嘉立创 EDA 专业版里真复刻一块板 → 逐引脚验证等价 → DRC/官方校验全绿，全程拒绝 Mock 冒充真实。

- 参赛话题：`#嘉立创EDA AI生态热身赛`
- 开源许可：MIT（见根目录 `LICENSE`，含第三方边界说明）
- 模型接入：DeepSeek `deepseek-chat`（实测验证记录见 `docs/MODEL_VERIFICATION.md`）

---

## 0. 30 秒了解本项目做到了什么

| 目标 | 结果 |
|---|---|
| 可复刻性评估 | `pic_programmer`（63 器件/111 网络/3 层板）终态 RI **98.0**（D25/S35.0/M25.0/C13），逐维可复算 |
| 文档逆向补全 | 真实 DeepSeek 反推 README/BOM/FAB/ASSEMBLY/TEST **5/5 落盘**，事实自检 0 冲突 |
| 真实供应链 | 立创商城 MCP（OAuth 2.0 + PKCE）**56/56 采购件实时 instock** |
| 智能体 | 13 专家 DAG + 独立 Critic 结构化裁决 + HITL 默认拒绝；**v1.8 许愿式复刻智能体端到端 REPRO_OK** |
| 真复刻 | 两条路径均 REPRO_OK：v1.7 手工规格 + **v1.8 智能体链路**（网表 0 差异、布局布线 3/3、DRC 0 违规、官方校验 0 error） |
| 真实回写 | 原理图 Source API 真实回写打通（双门控：`CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`）；PCB 画布回写如实未打通 |
| 质量护栏 | 16 套件 **309/309** 离线用例；变异测试 10/10 |

---

## 1. 三类读者从这里开始

### A. 赛事评委 / 想快速验证真实性
1. 读 `README.md` §2（核心能力）→ §10（证据与校验）
2. 一键复算离线护栏（免凭证，纯标准库）：
   ```bash
   python cases/run_cases.py
   ```
   预期：案例 1–4 全部 `[PASS]`，退出码 0，约 16 秒。
3. 核对证据哈希（可选）：
   ```bash
   sha256sum -c evidence/SHA256SUMS.txt   # 在仓库根目录执行（Windows 用 git bash）
   ```
4. 想看"智能体真的自己复刻了一块板"：读 `docs/wishful_agent_REPRO_OK_v39.md`
   （完整战报）与 `evidence/wishful_agent/run_v39_repro_ok.json`（原始数据）、
   `evidence/wishful_agent/repro_v39.eprj3/`（复刻工程实体，可用嘉立创 EDA 专业版打开）。

### B. 工程师 / 想复现与二次开发
1. 环境要求：Python 3.11+（零第三方依赖，仅标准库）；可选：本机安装
   [嘉立创 EDA 专业版（lceda-pro）](https://pro.lceda.cn/) 用于真复刻与回写。
2. 云端引擎：`cloud/` 即完整源码（与 `dist/chiprevive_cloud_v1.8_20270101.zip` 逐字节同源）。
3. 离线全量护栏：
   ```bash
   cd cloud
   python tests/run_all.py        # 预期：全部 16 个 Python 套件通过，预期用例累计：309
   ```
4. 接真实凭证（可选，离线功能不依赖任何凭证）：
   - DeepSeek：环境变量 `LLM_API_KEY`
   - 立创商城 MCP：环境变量 `LCSC_MCP_TOKEN`（OAuth 2.0 + PKCE 获取流程见
     `cloud/` 内 `lcsc.py` / WorkBuddy 托管 OAuth 说明）
   - 凭证**一律不入库**；离线护栏会自动清除这些环境变量（边界 6）。
5. 真复刻两条路径：
   ```bash
   # 路径一（v1.7 手工规格）：规格文件在 data/samples/demo_sensor.repro.json
   python cloud/scripts/repro_board.py --source cloud/data/samples/demo_sensor.eprj3 \
          --spec cloud/data/samples/demo_sensor.repro.json

   # 路径二（v1.8 智能体链路）：一句自然语言许愿，LLM 自主规划
   python cloud/src/wishful_repro.py \
          --wish "把 demo_sensor 电压分压小板复刻成可直接打样采购的最小板：R1/R2 用 0603 10kΩ 立创现货电阻，J1 用 2.54mm 1x2 排针，保持 VCC/SIG/GND 三网络不变" \
          --source cloud/data/samples/demo_sensor.eprj3 \
          --approve-repro --name "My Repro Board"
   ```
   前提：本机安装 lceda-pro 且已登录；复刻过程会自动新建工程、放件、连线、
   导入 PCB、布局布线、DRC、官方校验、重开复核。PCB 导入的层警告弹窗会被
   自动确认（gdigrab+PIL 定位蓝色确认按钮 + 点击后二次抓帧验证）。

### C. 普通用户 / 直接用桌面程序
1. 桌面应用在 `desktop/`：`ChipRevive.exe`（C 原生启动器，自动找系统 Python 3.11+
   拉起 GUI）或 `ChipRevive.cmd`。使用说明见 `desktop/README.txt`。
2. GUI 布局：三栏 IDE（左工程树 / 中预览+功能页 / 右报告侧栏），含
   **许愿式开发**页签——输入愿望即可看到智能体规划→核验→Critic→批准的全过程，
   成板后预览框自动切到嘉立创 EDA 真实画布渲染图。
3. `desktop/data/` 为运行时自动生成（缓存、报告、上次工程记录），不入库。

---

## 2. 目录详解

```
chiprevive-competition-trace/
├── README.md            中文总说明（能力/验收/边界/话题）
├── ACCEPTANCE.md        G1–G11 目标逐条验收 + L1–L8 限制披露 + C 节评委复算方法
├── TIMELINE.md          逐日/逐指挥单时间线
├── LICENSE              MIT 许可证 + 第三方边界
│
├── cases/               5 个可运行案例（案例 1–4 离线免凭证，案例 5 需真凭证）
│   ├── case1_guardrail.py           离线全量护栏（16 套件 309/309）
│   ├── case2_geometry_approval.py   几何提案默认拒绝 vs 显式批准（两态可复现）
│   ├── case3_wishful_experts.py     13 专家许愿模式（critical/warning/RI 可复算）
│   ├── case4_supply_degradation.py  无凭证诚实降级（S=0 + LCSC_SUPPLY_UNAVAILABLE）
│   ├── case5_real_api.py            真 API 端到端（RI 98.0，需自备凭证）
│   └── run_cases.py                 一键运行全部
│
├── cloud/               云端/CLI 引擎（v1.8 终态源码，零第三方依赖）
│   ├── src/             评分（RI D25/S35/M25/C15）、供应链访问器 supply_by_ref、
│   │                    多智能体（13 专家 + Critic + HITL）、几何提案、
│   │                    wishful_repro.py（许愿式复刻智能体）、eprj3_reader、
│   │                    lcsc.py（立创 MCP 契约）、process_capability（能力快照）
│   ├── scripts/         repro_board.py（9 步真复刻执行器：建工程→放件→auto_wire
│   │                    自动连线→网表比对→PCB 导入→布局布线→DRC→官方校验→重开复核）
│   ├── tests/           16 套件 309 项 + run_all.py（自动清凭证，边界 6 固化）
│   ├── data/samples/    demo_sensor（3 器件教学板）/ pic_programmer（63 器件）等样例
│   └── reports/         运行产物目录（脱敏后入库）
│
├── desktop/             桌面真应用（同一引擎的第二形态交付）
│   ├── ChipRevive.exe   C 原生启动器（44KB，无运行时依赖；源码见 desktop/ 下说明）
│   ├── app/             gui.py（三栏 IDE + 许愿式开发页签）、backend.py（真实后端，
│   │                    real_eda_writeback 双门控回写）、realview.py（嘉立创 EDA
│   │                    真实画布渲染图抓取，官方 getCurrentRenderedAreaImage 通道）
│   ├── core/ adapters/  桌面侧引擎封装与适配层
│   ├── scripts/ tests/  repro_board.py / run_all.py / test_v18.py 副本（与 cloud 同步）
│   ├── samples/ reference/  样例与参考工程
│   └── data/            运行时生成（不入库）
│
├── docs/                全部文档（见 §3 阅读地图）
├── evidence/            全部实测证据（见 §4 证据地图）
└── dist/                v1.1–v1.8 八个版本工程包（不可变归档）
    ├── chiprevive_cloud_v1.1_20261228.zip … v1.6_20261230.zip
    ├── chiprevive_cloud_v1.7_20261230.zip   （取自 git 提交 79f817a 的 cloud 树）
    └── chiprevive_cloud_v1.8_20270101.zip   （取自 git 提交 3dcda4a 的 cloud 树，REPRO_OK 终态）
```

---

## 3. 文档阅读地图（按目的找文档）

| 你想了解 | 去读 |
|---|---|
| 项目全貌与最终结论（自包含） | `docs/00_PROJECT_STATUS.md` |
| 每个版本改了什么 | `docs/CHANGELOG.md`（v1.1→v1.8 + 2027-01-01 修订） |
| 目标完成度与限制 | `ACCEPTANCE.md`（A 达成 / L1–L8 披露 / C 复算方法） |
| 每个案例的命令与预期输出 | `docs/TEST_CASES.md` |
| 用了什么模型、怎么验证的 | `docs/MODEL_VERIFICATION.md` |
| 提交是否满足赛事要求 | `docs/SUBMISSION_CHECKLIST.md` |
| 开发过程是否真实连续 | `docs/DEV_RECORD.md` + `git log --reverse` |
| 智能体复刻 REPRO_OK 全过程 | `docs/wishful_agent_REPRO_OK_v39.md` |
| 指挥单逐条交付记录 | `docs/return_reports/001–006` |
| 每阶段断点交接 | `docs/checkpoints/` |
| 演示视频怎么录、分镜 | `docs/VIDEO_SCRIPT.md` |
| 已知边界（11 条） | `README.md` §11 / `docs/00_PROJECT_STATUS.md` §7 |

## 4. 证据地图（原始实测数据）

| 证据目录 | 内容 | 对应文档口径 |
|---|---|---|
| `evidence/real_api/` | 真 DeepSeek + 真立创 MCP 端到端报告 JSON/MD，5 个落盘文档快照 | RI 98.0、5/5 文档 |
| `evidence/approval_off/` | 未批准态报告（39/56 现货），对照 S=24.4 | 未批准 RI 87.4 |
| `evidence/partno/` | 39 条 sidecar 真 MCP 核对 + 17 条指挥端审批 | S 维口径 |
| `evidence/real_writeback/` | 原理图 Source API 真实回写（primitiveId、落盘、校验 0 error） | 边界 4 / L2、L7 |
| `evidence/repro_board/` | v1.7 手工规格真复刻：报告、复刻工程、实拍截图与边界披露 | G11 路径一 |
| `evidence/wishful_agent/` | v1.8 智能体链路 REPRO_OK：run_v39_repro_ok.json、run_v39.log、复刻工程 repro_v39.eprj3、README 披露 | G11 路径二 |
| `evidence/SHA256SUMS.txt` | 上述全部文件 + dist 八包 + 关键文档的 SHA256 清单 | 防篡改校验 |

## 5. 版本演进一览

| 版本 | 日期 | 标志性改动 | 对应归档 |
|---|---|---|---|
| v1.1 | 12-28/29 | 修真实立创 MCP 3 处契约差异；接 DeepSeek/MCP/lceda-pro | `dist/…v1.1…zip` |
| v1.2 | 12-29 | D1–D31 满级回升：独立 Critic + HITL + 文档真落盘 | `dist/…v1.2…zip` |
| v1.3 | 12-30 | 13 专家几何提案（默认拒绝/显式批准仅写内存 IR） | `dist/…v1.3…zip` |
| v1.4 | 12-30 | S 维排除非采购件与显式审批契约；能力快照只读基线 | `dist/…v1.4…zip` |
| v1.5 | 12-30 | 能力快照 3 处缺陷修复；D30 载流/阻抗联立 | `dist/…v1.5…zip` |
| v1.6 | 12-30 | FAB.md 真实落盘消除占位满分；RI 73.0→98.0 | `dist/…v1.6…zip` |
| v1.7 | 12-31 | 真复刻闭环（手工规格路径 REPRO_OK） | `dist/…v1.7…zip` |
| v1.8 | 12-31/01-01 | **许愿式复刻智能体 WishfulReproAgent**；2027-01-01 端到端 REPRO_OK | `dist/…v1.8…zip` |

## 6. 红线（对二次开发者的承诺，也是贡献者须知）

1. **不**自动下单/付费；**不**硬编码凭证；凭证一律环境变量/外部托管，不入库。
2. **不**把 Mock/DryRun/Fallback 冒充真实：真 API 结果单独标注
   `real_api={'llm': True, 'lcsc': True}`；无凭证诚实降级（S=0）。
3. 写操作先独立 Critic 再 HITL；真实回写另需
   `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True` 双门控。
4. 口径变更必须更新 `docs/CHANGELOG.md` 并在提交信息中说明，不得静默改断言。

## 7. 许可证

MIT —— 详见根目录 `LICENSE`（含第三方内容边界说明：运行时在线服务归各自权利人，
本仓库不含其代码与密钥）。
