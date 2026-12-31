# 真实 EDA 回写实测记录（原理图 Source API）

- **日期**：2026-12-31
- **工具**：嘉立创 EDA 专业版 `lceda-pro` V4.1.140，CLI `v41.2.1-jlc-sa-win-x64.6`，桥接 `4.1.140.8cc86230`
- **通道**：**原理图 Source API**（`eda.sch_SourcePrimitiveText.add` → `eda.sch_SourceDocument.waitForPersistReady` → `eda.sch_Document.waitForAllDocsConsistent`）
- **执行入口**：桌面真应用后端 `desktop/app/backend.py::real_eda_writeback(session_id, project_id, operation, approved, log)`
- **探针工程**：`D:/迁移/文档/LCEDA-Pro/projects/chiprevive-eda-demo.eprj3`（由本机测试工程 `chiprevive-e2e.eprj3` 复制，**不改动用户原始样例**）
- **会话**：`session_id = 9648ffcf-f5ba-453e-954c-4baf6535bf60`
- **工程**：`project_id = a62ac5c2882e2735762058bf5a88aa5d4e907b6565c43c6a0bebb6245402cb16`

## 实测结果

| 步骤 | 调用 | 实测输出 | 结论 |
|---|---|---|---|
| 0 | `eda_status()` / `lceda-pro doctor` | `connected=true`，`桥接版本匹配 versionMatch=true`；桌面应用状态灯由橙转绿：「CLI v41.2.1-jlc-sa-win-x64.6 就绪 · 编辑器会话已连接」 | 会话连通 |
| 1 | 未批准：`real_eda_writeback(..., approved=False)` | `PermissionError: 未获得用户对真实写入的明确批准` | **门控生效，未写入** |
| 2 | 人工批准：`real_eda_writeback(..., approved=True)` | `submit: ok=True, primitiveId=39f029dee48a47fc`；`text="ChipRevive-RW {\\"action\\": \\"annotate_review_note\\", ...}"` | 提交成功 |
| 3 | 持久化屏障 | `persist: ready=True, pendingDocs=[]`（`waitedMs=0`） | 落盘就绪 |
| 4 | 一致性屏障 | `consistent: consistent=True, timeout=False` | 文档一致 |
| 5 | 磁盘校验：`sch/Schematic1/P1.esch2` | `ChipRevive-RW` 注记 8 处；**含本次 `primitiveId 39f029dee48a47fc` = True** | 真实落盘 |
| 6 | 官方格式校验 `lceda-pro format validate --file P1.esch2` | `ok=true`；`error=0 / warning=1 / info=1`（warning 为页文档段缺 CANVAS，info 为跨文档引用不在本文件） | 格式合法 |

## 附带修复（真实缺陷）

`desktop/app/backend.py::real_eda_writeback` 原先在 `submit` 成功后调用 `runner.waitForPersistReady()` / `runner.waitForAllDocsConsistent()`，但 `LcedaRunner` 只实现了 `__call__` 协议（`runner({'method': 'waitForPersistReady', 'timeout': ...})`），导致首次实测出现 `AttributeError`（提交本身已成功）。已修复为按 runner 协议调用等待屏障，并同步到 `D:/ChipRevive` 桌面安装与仓库 `desktop/` 副本；修复后实测 `persist ready=true`、`consistent=true`。

## 如实边界（不夸大）

- 本次真实落盘的是**原理图审阅注记文本**（`sch_SourcePrimitiveText.add`）到 `.esch2`，不是 PCB 版图修改。
- **PCB 画布回写仍未打通**（lceda-pro V4.1.140 保存产物与行式 codec / 校验器不兼容），仍作为边界 4 披露，不作为可用通道。
- 未执行自动下单/付费；所有写入均在**探针副本**上完成，未修改 `D:/ChipRevive/samples` 原始样例。

## 证据文件

| 文件 | 内容 |
|---|---|
| `result.json` | 本次回写结构化结果（session/project/primitiveId/屏障/磁盘校验） |
| `terminal_output.png` | 终端真实输出：未批准被拒、批准后 submit/persist/consistent、落盘校验 |
| `schematic_after_writeback.png` | lceda-pro 编辑器画面：探针工程原理图（R1/R2/J1）与真实写入的 `ChipRevive-RW` 注记 |
| `P1_after_writeback.esch2` | 写入后的原理图文件副本（151,729 B；官方 `format validate` 0 error） |

## 复现

```powershell
# 1) 已登录的 lceda-pro 可见会话打开探针工程
lceda-pro open --path "D:/迁移/文档/LCEDA-Pro/projects/chiprevive-eda-demo.eprj3" --no-headless
# 2) 聚焦该工程窗口后，读取会话与 projectId（需等加载完成并打开原理图页）
lceda-pro invoke --session <sessionId> --code "return await eda.dmt_Project.getCurrentProjectInfo();"
# 3) 运行演示脚本（真实写一条审阅注记；未批准调用应先被拒绝）
python writeback_demo.py    # 见 docs/VIDEO_SCRIPT.md / 视频演示用脚本
```

> 统一参赛话题：`#嘉立创EDA AI生态热身赛`
