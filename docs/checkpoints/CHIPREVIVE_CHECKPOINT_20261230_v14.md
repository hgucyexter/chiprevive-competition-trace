# ChipRevive 断点交接单（2026-12-30 v1.4 收工固定）

> 用途：固定 004 未完成任务收口后的真实状态。历史固定单 `CHIPREVIVE_CHECKPOINT_20261229.md`、`CHIPREVIVE_CHECKPOINT_20261230.md` 保持原样不改写。

## 1. 当前版本与代码位置

| 项 | 位置 | 状态 |
|---|---|---|
| 活代码主线 | `chiprevive_cloud/` | v1.4，`src/` 主线 |
| 桌面可视化真应用 | `D:/ChipRevive/` | v1.4，与主线同步，`ChipRevive.exe` 双击启动 |
| 已核对料号 sidecar | `data/samples/pic_programmer.lcsc_map.json` | 39/63 真 MCP 严格核对；7 个非采购件排除 |
| 指挥端显式审批单 | `data/samples/pic_programmer.lcsc_approval.json` | 四组批准 17 条，`approved_by + reason` + 真 MCP 现货；`--clear` 可撤销回退 24.4 |
| 审批清单 | `docs/pic_programmer_partno_review.md` + `reports/pic_programmer_partno_review.json` | 8 组真 MCP 候选 + 2 组已由指挥端明确型号/容量 |
| 能力快照 | `src/process_capability/capabilities_snapshot.json` | 只读基线已启用，SHA256 `bb34d46a…462e` |
| 真 API 证据 | `D:/ChipRevive/data/reports/20261230_180717_pic_programmer.json/.md` | DeepSeek + 立创 MCP，98s，RI 73.0→98.0，S=35.0（56/56） |

## 2. 交付件（实测 SHA256）

| 文件 | 字节 | SHA256 |
|---|---|---|
| `chiprevive_cloud_v1.1_20261228.zip` | 458,697 | `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22` |
| `chiprevive_cloud_v1.2_20261229.zip` | 496,498 | `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f` |
| `chiprevive_cloud_v1.3_20261230.zip` | 562,983 | `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6` |
| `chiprevive_cloud_v1.4_20261230.zip` | 586,575 | `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2` |
| `chiprevive_return_report_001.md` | 9,298 | `a04c88b79742a8cedc36ceea88b0b17794c77224e7be9a31641db26c77874073` |
| `chiprevive_return_report_002.md` | 15,141 | `3361893a5f15dc87257b7e94211bee2cb8537fd0197d9096fd85417e1f30356b` |
| `chiprevive_return_report_003.md` | 8,285 | `48a14675d6a8471dccdace33419634d890132a2114df80513b2b66de38d7f298` |
| `chiprevive_return_report_004.md` | 见实测 | `ef5e87cbc17102a31e65df6fdcfff49cc08dc33b09e827de23b9e35212957d57` |
| `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md` | 已更新至 §12 | 本地接线与 v1.1–v1.4 回传总报告 |
| `chiprevive_all_artifacts_20261228.zip` | 2,698,229 | `62eec8855794564af99393056f5c9d0780c425ebdb7ecb4d77d16c1aa27c1350` |

## 3. 验证数字（实测）

- 12 套件 **264/264**（v1.3 239 + `test_v14.py` 25；显式口径变更 3 处已记 CHANGELOG 与回令 004），连续两次逐字节一致；主线与桌面版均全绿。
- 变异 **10/10 KILLED**；Node 2 夹具 `0 error/0 warning`；卫生扫描 0 命中、零第三方依赖。
- 桌面真 API（18:05–18:07，98s）：**56/56** 真实料号逐件实时 `instock`，`UNRESOLVED_NO_PARTNO` 0 条，4 文档落盘，RI **73.0→98.0**，S=**35.0（满级）**。

## 4. 未完成项（005 单起点）

| 优先级 | 事项 | 卡点 |
|---|---|---|
| 中 | 飞书共享箱自动上传 | 组织安全策略阻断（`21001 scope blocked`），需管理员放开 scope；保持挂起、勿重复尝试授权；回传以本地 md/zip 为准 |
| 低 | D30 矩阵接入报告章节 / 其他工程复用审批机制 | 无外部依赖，可选增强 |

004 单全部工程任务已闭环；S=35.0 由指挥端四组显式批准支撑，审批单可 `--clear` 撤销回退 24.4。

## 5. 红线与开工自检

- 不自动下单/付费；不硬编码凭证；不把 Mock/DryRun/Fallback 冒充真实；不臆造料号、不擅自批准型号/封装变更；缺能力诚实降级并记 Diagnostics；目标值不得写成实测；零第三方依赖。
- 离线验收须在子进程清除 `LLM_API_KEY`/`LCSC_MCP_TOKEN`（边界 6）；快照仅人工刷新、运行时只读（004-2）。

```bash
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16"
sha256sum chiprevive_cloud_v1.4_20261230.zip chiprevive_return_report_004.md
cd chiprevive_cloud && env -u LLM_API_KEY -u LCSC_MCP_TOKEN \
  PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py
```
