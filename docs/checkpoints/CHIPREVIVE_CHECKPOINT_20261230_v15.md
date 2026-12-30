# ChipRevive 断点交接单（2026-12-30，v1.5 / 005）

> 本单固定 005 收工状态；历史固定单 `CHIPREVIVE_CHECKPOINT_20261229.md`、
> `CHIPREVIVE_CHECKPOINT_20261230.md`、`CHIPREVIVE_CHECKPOINT_20261230_v14.md` 保持原样。

## 1. 当前版本与路径

- 主线：`C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud/`
- 桌面真应用：`D:/ChipRevive/`，双击 `ChipRevive.exe` 启动；代码与主线逐文件同步。
- 版本：**v1.5**（005：能力快照只读基线 + D30 完整落地）；指挥单 001–004 均已闭环，005 两项工程任务已完成。

## 2. 交付件实测校验和（2026-12-30 收工）

| 交付件 | 大小 (B) | SHA256 |
|---|---|---|
| `chiprevive_cloud_v1.5_20261230.zip` | 595,377 | `39fb3275c5c42235e99b4a9c7f12195ae5cd373053b737a2dd318bacd4d8134a` |
| `chiprevive_cloud_v1.4_20261230.zip` | 586,575 | `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2` |
| `chiprevive_return_report_005.md` | 见实测 | `4e48dd46b6eb451cf2dfaa0f4f1b18e32f157b44adc9aa9a46d11cf1ded215cf` |
| `chiprevive_return_report_004.md` | 见实测 | `ef5e87cbc17102a31e65df6fdcfff49cc08dc33b09e827de23b9e35212957d57` |
| `chiprevive_all_artifacts_20261228.zip` | 见同目录压缩包实际值 | 含 v1.1–v1.5 全部回令/工程包、本单与飞书说明，避免自引用漂移 |
| `CHIPREVIVE_FEISHU_CLARIFICATION_20261230.md` | 3,705 | `90353007e772187965f758e5fe0e227382d8946668ac0ae56d39ab4b476133ce` |
| `src/process_capability/capabilities_snapshot.json` | 见实测 | `5405c818c97614aac971a002761d3c9095368fec561868629f707790f3109bea` |

## 3. 验证数字（实测）

- 13 套件 **284/284**（v1.4 264 + `test_v15.py` 20，0 处既有断言改动），凭证隔离口径连续两次逐字节一致；主线与桌面均全绿。
- 变异 **10/10 KILLED**；Node 2 夹具 `0 error/0 warning`；卫生扫描 0 命中、零第三方依赖。
- 快照 6 类篡改/损坏全部回退内置；4 档 `page_exact` 精确选档；报告披露 `capability_snapshot` 且 `integrity='sha256_verified'`。
- 桌面真 API（18:17:31–18:18:21，98s）：`real_api={'llm': True, 'lcsc': True}`，56/56 实时 `instock`，4 文档落盘，RI **73.0→98.0**，S=35.0，M=25.0；报告 `D:/ChipRevive/data/reports/20261230_181821_pic_programmer.json/.md`。

## 4. 未完成项（仅外部挂起）

| 优先级 | 事项 | 卡点 |
|---|---|---|
| 中（已定性为非必需） | 飞书共享箱自动上传 | 组织安全策略阻断（`21001 scope blocked`），需管理员放开数据安全 scope；**结论：对当前交付无实质意义，保持挂起，勿再重试或新建应用**，回传以本地 md/zip 为准（详见 `CHIPREVIVE_FEISHU_CLARIFICATION_20261230.md`） |
| 低 | D30 一阶模型升级为认证结论 | 需场求解器或板厂阻抗条/热仿真实测数据 |

## 5. 跨天红线口径

- 不自动下单/付费；不硬编码凭证；不把 Mock/DryRun/Fallback 冒充真实；无料号时 S 必须保持「不可评」或诚实扣分；目标值不得写成实测；零第三方依赖。
- 离线测试必须在子进程清除 `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`/`LCSC_MCP_TOKEN`/`LCSC_MCP_REFRESH_TOKEN`/`CHIPREVIVE_ALLOW_REAL_WRITE`（边界 6）。
- 快照运行时只读，不联网、不自动更新；更新需人工执行 `scripts/fetch_capabilities.py` 并把版本/哈希记入 CHANGELOG（边界 9）。
- 口径变更须单列 `CHANGELOG.md` 与回令，不得静默改断言。

## 6. 开工自检命令

```bash
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud"
env -u LLM_API_KEY -u LLM_BASE_URL -u LLM_MODEL -u LCSC_MCP_TOKEN -u LCSC_MCP_REFRESH_TOKEN -u CHIPREVIVE_ALLOW_REAL_WRITE PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16"
sha256sum chiprevive_cloud_v1.5_20261230.zip chiprevive_return_report_005.md chiprevive_all_artifacts_20261228.zip
```
