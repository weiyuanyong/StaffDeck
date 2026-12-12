# Repository Guidelines

## Project Structure & Module Organization

StaffDeck combines a Python 3.11+ FastAPI service with a React/TypeScript console. Backend application code lives in `backend/app/`; entry points such as `backend/single_port_app.py` support the desktop and single-port runtime. Backend tests are in `backend/tests/`, and the supported conversation runtime is Harness v3. Frontend code is in `frontend-enterprise/src/`, with static assets in `frontend-enterprise/public/` and colocated `*.test.ts` or `*.test.tsx` files. Use `scripts/` for development lifecycle tooling and `packaging/` for platform release assets.

## Build, Test, and Development Commands

- `python3 -m venv backend/.venv && backend/.venv/bin/python -m pip install -e "backend[dev]"` installs backend and test dependencies.
- `npm --prefix frontend-enterprise ci` installs the locked frontend dependencies.
- `python3 prepare.py --no-cli-link` prepares the OSS frontend, Harness v3 runtime, and local Python SDK after installing or updating source; Python dependencies alone do not produce the engine entry point.
- `scripts/dev_up.sh --detach` prepares missing OSS Harness runtime/SDK artifacts, builds the frontend and starts the single-port app. Preparation completes before stopping existing services; use `scripts/dev_status.sh` and `scripts/dev_down.sh` to inspect or stop it.
- `backend/.venv/bin/python -m pytest backend/tests` runs the backend suite.
- `backend/.venv/bin/ruff check backend` checks Python style.
- `npm --prefix frontend-enterprise test` runs Vitest; `npm --prefix frontend-enterprise run build` performs TypeScript checking and the production Vite build.
- Run `i18n:check` and `config:check` from `frontend-enterprise` when changing UI text or Vite environment usage.

## Coding Style & Naming Conventions

Python uses four-space indentation, type hints, `snake_case` functions/modules, and `PascalCase` classes; Ruff targets Python 3.11 with a 100-character line limit. TypeScript is strict and follows the existing two-space, single-quote, semicolon style. Name React components in `PascalCase`, hooks with `use...`, and tests after the unit under test. Prefer the `@/` alias for frontend imports.

## Testing Guidelines

Name Python tests `test_*.py` and frontend tests `*.test.ts(x)`. Add focused regression tests for behavior changes, especially permissions, persistence, streaming, and channel routing. No numeric coverage threshold is configured; changed paths should still be exercised. For UI changes, also verify the affected route and user role in a browser.

## Commit & Pull Request Guidelines

Follow the history’s concise Conventional Commit pattern, such as `feat(channels): add binding status` or `fix: reject unsafe avatar URLs`. Keep commits focused. Pull requests should explain intent and risk, link relevant issues, list tests run, and identify routes and roles used for UI validation. Include screenshots for visible changes and preserve unrelated worktree changes.

## Security & Configuration

Copy `backend/.env.example` to `backend/.env`; never commit secrets or channel credentials. Use strong `APP_SECRET` values and least-privilege external credentials. The supported production migration path currently assumes SQLite.

## Agent skills

### Issue tracker

Do not create or manage issues for this repository. See `docs/agents/issue-tracker.md`.

### Triage labels

Issue triage labels are not used. See `docs/agents/triage-labels.md`.

### Domain docs

Use the single-context documentation layout. See `docs/agents/domain.md`.

请先阅读 docs/ai/project-rules.md；其中包含固定分支、远端及整个项目提交推送约定。

<!-- BEGIN GENERATED PROJECT RULES -->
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
<!-- END GENERATED PROJECT RULES -->
