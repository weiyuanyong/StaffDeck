# 项目权威协作规则

交互默认使用简体中文。项目规范及用户当次明确指令优先于通用新建分支流程；不得覆盖工具自身的权限约束。
本文是长期规则正文；本机自动记忆仅保存索引与环境补充。修改规则后运行主仓库 scripts/ai/check_project_rules.py --sync，再运行不带参数的检查。

本仓库固定分支：mingjia-branding；推送远端：origin。

## 日常开发、提交与推送分支（永久约定）

| 仓库 / 目录 | 固定分支 |
|---|---|
| 主仓库（根目录） | `main` |
| 明佳后台管理系统（`apps/mingjia`） | `wyy-dev` |
| 明佳数字员工系统（`apps/digital-employees`） | `mingjia-branding` |
| 明佳电动自行车充电服务（`apps/electric`） | `main` |

日常代码更新、开发维护、提交和推送，永远使用对应仓库的上述固定分支。此约定优先于通用的新建功能分支或 `codex/` 分支工作流；除非用户明确修改约定，不另建开发分支。

操作前核对目标仓库当前分支与推送目标，不要把根仓库的 main 规则套用到嵌套仓库。若分支不符，先保护未提交修改再切换，禁止为切换分支强制重置或丢弃修改。

## 快捷指令：commit and push

当用户输入 `commit and push` 时，默认授权执行整个项目四个仓库的完整提交与推送，无需再次询问范围或推送许可：
- 主仓库（根目录）：提交全部未忽略改动，推送至 `origin/main`（项目 Gitea，`100.122.14.102`）。
- `apps/mingjia`：提交全部未忽略改动，推送至 `origin/wyy-dev`（个人 FastapiAdmin 仓库）。
- `apps/digital-employees`：提交全部未忽略改动，推送至 `origin/mingjia-branding`（个人 StaffDeck 仓库）。
- `apps/electric`：提交全部未忽略改动，推送至 `origin/main`（电动自行车充电服务 Gitea 仓库，`100.122.14.102`）。

包括新增、修改、删除项，遵循现有 .gitignore；操作前核对分支和远端，按实际改动生成提交信息；没有改动则跳过创建提交，但仍推送已有未推送提交。完成后核对四个工作区状态及远端分支提交，报告结果。不默认强制推送或丢弃修改，遇到失败须如实报告。用户当次明确指定的范围或限制优先。


## 统一执行方式
收到 commit and push 后，先定位主仓库并阅读四个仓库实际差异，为 root、mingjia、digital-employees、electric 分别准备有意义的提交信息。
使用主仓库 scripts/ai/commit_and_push.py --messages <本地JSON文件> --execute。JSON 键为上述四个仓库 ID。
脚本不带 --execute 时仅预检（会联网并 fetch 对象，但不提交或推送）。
必须报告每个仓库状态；任何失败不等于整体成功。不得强推或自动解决非快进冲突。
仅克隆子仓库时不得把 commit and push 静默解释为只推送当前仓库：明确报告缺失的主仓库或其他应用。用户明确限定当前仓库时按限定范围执行。
不在提交过程中并行修改仓库文件；四个仓库推送不是原子事务，部分失败后保留成功结果，修复原因后重跑。

## 本仓库工程说明
保留 AGENTS.md 中原有工程指南；同时遵循 docs/agents/domain.md，存在 CONTEXT.md 或 docs/adr 时先阅读。
