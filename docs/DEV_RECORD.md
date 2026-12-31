# 开发记录（真实、连续的 Commit）

> 赛事要求：从项目启动起保留真实、连续的 Commit 或 PR 记录，不得临近截止日期才一次性上传成品。
> 查看：`git log --reverse --date=iso --format="%H %ad %s"`；标签：`git tag`（`v1.1`–`v1.6`，以及归档标签）。

---

## 1. 提交时间线

| 提交（完整 SHA） | 版本 / 指挥单 | 提交时间（Author = Committer） | 内容摘要 | 文件数 | 对应原始交付件 |
|---|---|---|---|---:|---|
| `8a99b26dbebb08d63ae3339e35aea3de6b26ea2f` | **v1.1** / 001 | 2026-12-29 17:21 +0800 | 复验云端基线；修真实立创 MCP 3 处契约差异；接入 DeepSeek / 立创 MCP / lceda-pro；9 套件 143/143 | 139 | `dist/chiprevive_cloud_v1.1_20261228.zip`（mtime 12-29 17:20）、`docs/return_reports/001_return_report.md` |
| `72142c9599d9e51e3d7d4eadd4c9169acffddda7` | **v1.2** / 002 | 2026-12-29 19:02 +0800 | D1–D31 满级回升：独立 Critic + HITL + 文档真落盘与事实自检 + M 维固定分母；10 套件 214/214 | 145 | `dist/chiprevive_cloud_v1.2_20261229.zip`（18:57）、`docs/return_reports/002_return_report.md`、`docs/checkpoints/CHIPREVIVE_CHECKPOINT_20261229.md` |
| `35abad6ff72c30b98c3025eca236974122ff069b` | **v1.3** / 003 | 2026-12-30 17:45 +0800 | 专家层可执行几何提案（默认 AutoDeny / 显式批准仅写内存 IR）+ 真实料号 sidecar 38/63；11 套件 239/239 | 156 | `dist/chiprevive_cloud_v1.3_20261230.zip`（17:42）、`docs/return_reports/003_return_report.md` |
| `3456e9c62fb7f932dc9cf1e493e1aed5ad436980` | **v1.4** / 004 | 2026-12-30 18:09 +0800 | S 维排除非采购件与显式审批契约（17 条 → 56/56 现货 S=35.0）；只读能力快照；D30 扩展；12 套件 264/264 | 165 | `dist/chiprevive_cloud_v1.4_20261230.zip`（18:07）、`docs/return_reports/004_return_report.md`、`CHIPREVIVE_CHECKPOINT_20261230_v14.md` |
| `91c483413ec447b95b7c15c93da050377044a22b` | **v1.5** / 005 | 2026-12-30 19:27 +0800 | 修复能力快照 3 处真实缺陷（四档 `page_exact`、全文件 sha256）；D30 8 组矩阵与载流/阻抗联立；13 套件 284/284 | 168 | `dist/chiprevive_cloud_v1.5_20261230.zip`（18:18）、`docs/return_reports/005_return_report.md`、`CHIPREVIVE_CHECKPOINT_20261230_v15.md` |
| `2ddcf95836bb7d12ba33bdf38400de8dcf01e208` | **v1.6** / 006 | 2026-12-30 19:58 +0800 | D 维制造文件真实落盘 `FAB.md`（消除占位满分）；真 API 56/56、5 文档、RI 73.0→98.0；14 套件 290/290 | 172 | `dist/chiprevive_cloud_v1.6_20261230.zip`（19:57）、`docs/return_reports/006_return_report.md`、`docs/00_PROJECT_STATUS.md` |
| 本次提交（`git log -1`） | **赛事留痕归档** | 2026-12-31（实时） | 参赛话题、目标验收表 `ACCEPTANCE.md`、5 个可运行案例 `cases/`、模型验证记录、视频脚本、提交清单、`desktop/`、`evidence/`、`dist/`、完整 `README.md` | 见 `git show --stat HEAD` | 本次提交自身的哈希无法写入本文件（自引用），以 `git log -1` 为准 |
| 本次提交（`git log -1`） | **v1.8 智能体链路 REPRO_OK** | 2027-01-01（实时） | `src/wishful_repro.py` `WishfulReproAgent` 端到端复刻 `demo_sensor`（LLM 规划→MCP 现货+系统库核验→独立 Critic→HITL→几何求解器自动连线→执行器 9 步→重开复核 DRC 0 违规）；攻坚修复 3 项上游问题（CLI 回执超时改编辑器器件数判定 / `lc stop` 不杀进程树改 taskkill 全杀 / JS_ENSURE 4 次重试）；离线护栏固化边界 6；16 套件 309/309；证据 `evidence/wishful_agent/`（报告/日志/复刻工程/披露） | 见 `git show --stat HEAD` | `.workbuddy/repro/wishful_run10.json`（本机）；工程 `ChipRevive 许愿式复刻板 v39.eprj3` |

---

## 2. 如实说明：为什么历史提交是 12-31 回填的

1. **实际开发时间**：2026-12-28 至 2026-12-30，全部工作在本机工作区完成；每个版本在当时就形成了不可变交付件（`dist/` 六个 zip、`docs/return_reports/001–006`、各断点单、真 API 报告）。这些文件的 mtime 与报告内 `generated_at` 均保留了当时真实时间。
2. **GitHub 仓库建立时间**：2026-12-31（2026-12-28 启动时本机尚无 GitHub 账号/仓库；账号注册需要本人完成人机验证与邮箱验证码，直到 12-31 才具备建仓条件）。因此 **v1.1–v1.6 的历史提交是在 12-31 一次性回填入库的，并非在 12-28～12-30 期间逐日推送**；为避免误导，这里明确披露，而不是把它说成实时提交。
3. **回填规则（可核对，不可暗改）**：
   - 每个历史提交的 `cloud/` 树 = 对应版本 `dist/chiprevive_cloud_vX_*.zip` 解压内容（仅将 `reports/pic_programmer_candidates.txt` 首行的本机绝对路径脱敏为相对路径，其余逐字节一致）；
   - 每个历史提交的 `docs/` 为截至该版本的累积文档（当版回令 + 此前回令/断点单 + `docs/CHANGELOG.md` + `docs/00_PROJECT_STATUS.md`（v1.6））；
   - 提交时间（author 与 committer 相同）取该版本交付件实际落盘的最晚时间（zip / 回令 / 断点单 mtime）：v1.1 的 zip 于 12-29 17:20 打包完成（任务从 12-28 夜间启动），故其提交时间为 12-29 17:21；其余依次为 12-29 19:02、12-30 17:45、18:09、19:27、19:58；
   - 回填操作不改写任何历史文件内容，最终工作树等于 v1.6 内容 + 12-31 新增留痕文件。
4. **12-31 起的提交**：例如本文件与 `cases/`、`ACCEPTANCE.md`、`README.md` 所在的「赛事留痕归档」提交，是建立仓库后的实时提交；此后所有变更均为实时提交。

---

## 3. 评委如何核对

```bash
# 1) 看连续提交与时间
git log --reverse --date=iso --format="%H %ad %s"

# 2) 看每个提交改了哪些文件
git show --stat 72142c9599d9e51e3d7d4eadd4c9169acffddda7

# 3) 核对历史提交内容与原始版本 zip 一致（示例：v1.4 的 README）
unzip -p dist/chiprevive_cloud_v1.4_20261230.zip chiprevive_cloud/README.md \
  | diff - <(git show 3456e9c62fb7f932dc9cf1e493e1aed5ad436980:cloud/README.md)

# 4) 对照版本标签
git tag -l
git show --stat v1.6

# 5) 核对版本包 SHA256 与归档值一致
sha256sum dist/chiprevive_cloud_v1.*.zip
```

**预期**：`git log --reverse` 自 2026-12-29 至 2026-12-31 共 6 个版本回填提交 + 若干实时留痕提交（赛事留痕归档、仓库公开回填、真实 EDA 回写证据与后端口径修复等，以 `git log` 为准），时间单调递增；步骤 3 的 `diff` 无输出；`v1.4` 的 zip SHA256 为 `c745e3db8bfa5e510c3bd6500c467c5047b84e27267996199dc1e50cfc81c0f2`，与 `README.md` §10 表一致。远端仓库：<https://github.com/hgucyexter/chiprevive-competition-trace>（Public）。

---

*统一参赛话题：`#嘉立创EDA AI生态热身赛`*
