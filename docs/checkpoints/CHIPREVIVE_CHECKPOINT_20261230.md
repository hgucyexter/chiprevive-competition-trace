# ChipRevive 断点交接单（2026-12-30 收工固定）

> 用途：本机与云端都能读的一份文档，固定 003 高优先两项完成后的真实状态。
> 昨天的固定单 `CHIPREVIVE_CHECKPOINT_20261229.md` 保持原样不改写（历史快照）。
> 结论：指挥单 001、002 均已闭环；003 两项高优先已完成；未完成的是 004 建议与飞书组织授权。

---

## 1. 当前版本与代码位置

| 项 | 位置 | 状态 |
|---|---|---|
| 活代码主线 | `C:/Users/11628/WorkBuddy/2026-12-28-20-35-16/chiprevive_cloud/` | v1.3，`src/` 主线 |
| 桌面可视化真应用 | `D:/ChipRevive/` | v1.3，`ChipRevive.exe` + `app/gui.py` + `app/backend.py` + `core/`，与主线同步 |
| 已核对料号 sidecar | `data/samples/pic_programmer.lcsc_map.json`（桌面 `samples/` 与 `data/samples/` 同份） | 38/63 真 MCP 核对，25 条未匹配诚实留空 |
| 真 API 证据 | `D:/ChipRevive/data/reports/20261230_174057_pic_programmer.json/.md` | DeepSeek + 立创 MCP，86s，RI 59.1→84.1 |

## 2. 交付件（收工实测 SHA256）

| 文件 | 字节 | SHA256 |
|---|---|---|
| `chiprevive_cloud_v1.1_20261228.zip` | 458,697 | `a26b90fc93737de0b4dbc166ee7f003ffe7fd7290bfc361bbacd7dccff902b22` |
| `chiprevive_cloud_v1.2_20261229.zip` | 496,498 | `8f3b4229b1d4013acf0bf1d52860e283b91f443423a8a173085a72f9bb82914f` |
| `chiprevive_cloud_v1.3_20261230.zip` | 562,983 | `d5fa5be15dd991f049300a8caa4ac4a0450611b75ace9d6361cb1329ed558ce6` |
| `chiprevive_return_report_001.md` | 9,298 | `a04c88b79742a8cedc36ceea88b0b17794c77224e7be9a31641db26c77874073` |
| `chiprevive_return_report_002.md` | 15,141 | `3361893a5f15dc87257b7e94211bee2cb8537fd0197d9096fd85417e1f30356b` |
| `chiprevive_return_report_003.md` | 8,285 | `48a14675d6a8471dccdace33419634d890132a2114df80513b2b66de38d7f298` |
| `CHIPREVIVE_LOCAL_WIRING_REPORT_20261228.md` | 已更新至 §11 | 本地接线与 v1.1/v1.2/v1.3 回传总报告 |
| `chiprevive_all_artifacts_20261228.zip` | 2,093,345 | `5d05cba54931c40d03ad5a348f8f5592e2d6d637c2c20e76f2df9f7a238b5c36` |

## 3. 验证数字（实测，非目标值）

- 11 套件 **239/239**（既有 214 + `test_v13.py` 25，**0 处既有断言改动**），凭证隔离口径连续两次逐字节一致。
- 变异 **10/10 KILLED**；Node `validate-source.js` 2 夹具 `0 error, 0 warning`；卫生扫描 0 命中、零第三方依赖。
- 桌面真 API（17:39–17:40，86s）：`real_api={'llm': True, 'lcsc': True}`，38/38 真实料号逐件实时 `instock`，25 条 `UNRESOLVED_NO_PARTNO`，4 文档落盘，RI **59.1→84.1**，S=**21.1（35×38/63）**。
- `--approve-geometry` 判定用例：M 18.0→25.0（RI 33.0→40.0，+7.0）；默认 `AutoDeny` 记 `WRITE_DENIED_BY_HITL` 且 RI 不虚增。
- 线上契约第 4 处补丁：`_products` 兼容 `result.searchResult.items[].productVO`，真查 4 料号全部 `instock`。

## 4. 未完成项（004 单起点）

| 优先级 | 事项 | 卡点 / 需要什么 |
|---|---|---|
| 高 | 补全 `pic_programmer` 剩余 25 个器件的真实型号或可接受封装变更，端到端展示 S=35.0 满级 | 需指挥端确认具体型号/封装变更授权；详见 `docs/known_boundaries.md` 边界 8 与 `reports/pic_programmer_partno_evidence.json` |
| 中 | 是否启用 `scripts/fetch_capabilities.py` 板厂能力快照作运行时只读基线 | 需确认快照来源与更新频率 |
| 中 | 飞书共享箱自动上传 | 需组织管理员放开数据安全 scope 并发布应用，保持挂起、勿重复尝试授权 |
| 低 | D30 扩展 IPC-2152 多层板/2oz 矩阵与差分阻抗叠层联动 | 无外部依赖 |

## 5. 红线与口径（跨天不变）

- 不自动下单/付费；不硬编码凭证；不把 Mock/DryRun/Fallback 冒充真实结果。
- 缺能力诚实降级并记 Diagnostics；目标值不得写成实测；零第三方依赖。
- RI = D25/S35/M25/C15；M 固定分母 25 + `coverage`；S 只认真实料号，禁止 `comp.value` 当料号。
- 专家几何提案写内存 IR 须独立 Critic + `geometry_validator` + HITL 显式批准；不物化 `.eprj3`；真实写盘仍受 `CHIPREVIVE_ALLOW_REAL_WRITE=1` + `approved=True` 门控。
- 离线验收须在子进程清除 `LLM_API_KEY`/`LCSC_MCP_TOKEN`（边界 6）。
- 口径变更须单列 `CHANGELOG.md` 与回令，不得静默改断言。

## 6. 开工自检命令（只读）

```bash
cd "C:/Users/11628/WorkBuddy/2026-12-28-20-35-16"
sha256sum chiprevive_cloud_v1.3_20261230.zip chiprevive_return_report_003.md
cd chiprevive_cloud && env -u LLM_API_KEY -u LCSC_MCP_TOKEN \
  PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py
```

若 SHA256 与本单 §2 一致、套件 239/239，即可直接进入 §4。
