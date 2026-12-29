# ChipRevive 断点交接单（2026-12-29 收工固定）

> 用途：本机与云端都能读的一份文档，固定今天收工时的真实状态，明天从这里接着干。
> 状态口径：**指挥单 001、002 均已闭环**；未完成的是 003 单建议项与飞书组织授权，不是已交付内容的缺口。
> 本单只做状态固化，不重跑任务、不修改任何既有交付件（下列 SHA256 均为收工时实测）。

---

## 1. 当前版本与代码位置

| 项 | 位置 | 状态 |
|---|---|---|
| 活代码主线（工程包） | `C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud/` | v1.2，`src/` 为主线，与桌面版同步 |
| 桌面可视化真应用 | `D:/ChipRevive/` | v1.2，`ChipRevive.exe` + `app/gui.py` + `app/backend.py` + `core/` |
| 本地接线报告 | `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md` | 已更新到 v1.2 口径 |

桌面应用启动：双击 `D:\ChipRevive\ChipRevive.exe`（或 `ChipRevive.cmd`）。GUI 已在 18:55 后重启加载 v1.2。

## 2. 已闭环的交付件（含收工实测 SHA256）

| 文件 | 字节 | SHA256 |
|---|---|---|
| `chiprevive_cloud_v1.1_20261228.zip` | 458,697 | `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22` |
| `chiprevive_cloud_v1.2_20261229.zip` | 496,498 | `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f` |
| `chiprevive_all_artifacts_20261228.zip` | 1,471,309 | `27d7d598ec2d1eff00158dd9c1d7ad3add5e5a8d7b3f2e2c04ead89a81bbff37` |
| `chiprevive_return_report_001.md` | 9,298 | `a04c88b79742a8cedc36ceea88b0b17794c77224e7be9a31641db26c77874073` |
| `chiprevive_return_report_002.md` | 15,141 | `3361893a5f15dc87257b7e94211bee2cb8537fd0197d9096fd85417e1f30356b` |
| `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md` | 16,902 | `efcc78959ba093eb6af687049fbe8677c22bffe0c4a389b2c3ee161f4a8f2f42` |

回传云端以「本地回令 md + `@` 附件 zip」为准，不依赖飞书应用发布。

## 3. 收工时的验证数字（实测，非目标值）

- Python 护栏：10 套件 **214/214**（原 143 + `tests/test_v12.py` 71），连续两次逐字节一致。
- 变异测试 **10/10 KILLED**；Node `validate-source.js` 2 夹具 `ok=true`/`error=0`。
- 零第三方依赖、无密钥落盘、凭证扫描 0 命中。
- 桌面真 API 端到端（18:54–18:55，DeepSeek + 立创 MCP，48.6s）：`pic` RI **38.0 → 63.0**，4 个真文档落盘至 `D:\ChipRevive\data\reports\20261229_185456_pic_programmer_docs\`，`critic_independent=True` 且真实拒绝 4 条提案，诊断 78 条，报告 `20261229_185523_pic_programmer.json/.md`。
- `--multiagent`：`dag_layers=5`、`trace=11`、`critic_independent=True`；`--auto-supply` 诚实降级。
- D6 诚实归零：`pic` 63 条 `UNRESOLVED_NO_PARTNO`，S 维「63 器件无料号，S 不可评」。
- D13/D14/D15：`demo` M 25.0→18.0（coverage 0.72），`pic` 间距样本 2→157。

## 4. 未完成项（明天从这里继续）

即回令 002 §6 的 003 单建议，按优先级：

| 优先级 | 事项 | 卡点 / 需要什么 |
|---|---|---|
| 高 | 把 D4 结构化几何提案接入专家层，让 `--multiagent` 与专家评审产生真实 M/S 提分 | 需指挥端确认「专家提案可写 IR」的边界；当前离线路径 33.0→33.0 因提案默认 `dry_run=True` |
| 高 | 为 `pic_programmer` 样例补真实立创编号，端到端展示 S 维满级 | 需指挥端提供或确认样例器件料号；无料号时 S 必须保持不可评 |
| 中 | 评估启用 `scripts/fetch_capabilities.py` 生成板厂能力快照作运行时只读基线 | 需确认快照来源与更新频率；当前用内置 3 档 profile，脚本带 sha256 校验但未联网执行 |
| 中 | 飞书共享箱自动上传 | 需飞书组织管理员放开数据安全 scope 并发布应用（`21001` / organization security policy 阻断），本机侧不可自行解决 |
| 低 | D30 扩展至 IPC-2152 多层板/2oz 查表矩阵与差分阻抗叠层联动 | 无外部依赖 |

建议明天第一步：先向指挥端索取/确认「专家写 IR 边界」与「样例料号」两项输入，再动手改代码；飞书项保持挂起，不要重复尝试授权。

## 5. 红线与口径（跨天不变）

- 不自动下单/付费；不硬编码凭证；不把 Mock / DryRun / Fallback 冒充真实结果。
- 缺能力诚实降级并记入 Diagnostics；目标值不得写成实测；零第三方依赖。
- 口径：RI = D25 / S35 / M25 / C15；M 维固定分母 25 + `coverage`；严格状态 `instock/alt/unknown/eol=0`。
- 供应链统一访问器 `supply_by_ref(ir, supply, diagnostics=None)`；禁止用 `comp.value` 当料号。
- 真实回写需 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True`；lceda-pro `connected=false` 时界面标黄「暂不可真实回写」。
- 离线验收须在子进程清除 `LLM_API_KEY` / `LCSC_MCP_TOKEN`（边界 6），否则会触达真实服务。
- 口径变更须单列在 `CHANGELOG.md` §4 与回令中，不得静默改断言。

## 6. 明天开工自检命令（只读，不改状态）

```bash
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16"
sha256sum chiprevive_cloud_v1.2_20261229.zip chiprevive_return_report_002.md
cd chiprevive_cloud && python tests/run_all.py
```

若两条 SHA256 与本单 §2 一致、套件 214/214，则说明状态未被改动，可直接进入 §4。
