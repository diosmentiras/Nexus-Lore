# 开发与验证

建议使用 Python 3.11 或 3.12、Node.js 22.12+、npm 和 Git。日常开发不需要 Docker、API 密钥或已下载的模型。在项目根目录执行 `python run.py --setup --check` 可安装依赖、构建并用内存数据库自检。

## 热更新

后端与前端分两个终端运行。下例以 Windows PowerShell 为例。

```powershell
Set-Location backend
.\.venv-win\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 3000
```

macOS 和 Linux 从 `backend/` 执行 `source .venv/bin/activate` 后使用相同的 Python 命令。Windows 启动器也可复用已有的 `backend/.venv/Scripts/python.exe`。请不要在 WSL 与 Windows 之间共用虚拟环境或 `node_modules`。

手动安装可在 `backend/` 运行 `python -m venv .venv`，激活后运行 `python -m pip install -r requirements.txt`。前端从 `frontend/` 执行 `npm ci`。

## 运行测试

在已激活后端虚拟环境的终端中，从项目根目录执行以下命令。

```bash
cd backend
python -m pip install ruff==0.17.8
python -m compileall -q app tests scripts
ruff check app tests scripts/export_wiki.py ../run.py
ruff format --check app tests scripts/export_wiki.py ../run.py
python -m unittest discover -s tests -v

cd ../frontend
npm run format:check
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e
```

- 默认接口测试使用 SQLite 内存数据库。设置 `NEXUS_TEST_POSTGRES=postgresql+asyncpg://用户:口令@127.0.0.1:5432/测试库` 后运行同一组测试，即可覆盖 PostgreSQL。请使用有权创建临时 schema 的测试账号。每个用例创建并清理独立 schema。
- 浏览器测试要求 `python` 在当前 PATH 中能导入后端依赖。Playwright 启动独立的前端 3199 端口和测试 API 8199 端口，不复用个人数据库或真实模型。若使用已安装的 Chrome，在 PowerShell 设置 `$env:PW_CHANNEL = "chrome"` 后可省略 Chromium 下载。使用 `npm run test:e2e -- --project=mobile` 单测 390 像素布局。
- `npm run format` 使用 Prettier 整理前端。提交前确认格式化后的模板通过构建和页面测试。`docker compose config --quiet` 与 `docker compose -f docker/docker-compose.yml config --quiet` 可检查两份部署配置。实际镜像构建和服务联通测试需要 Docker Engine。
- [Studio verification](.github/workflows/ci.yml) 在主分支推送、拉取请求或手动触发时运行数据库、编译、类型、格式和浏览器检查。

## 数据维护脚本

`backend/scripts/` 下的命令面向特定文章集，不参与应用启动。除导出维基外，运行前请停止写入、备份数据，并在当前命令环境显式设置 `DATABASE_URL` 指向副本。历史脚本默认使用 `backend/data/dev.db`，不要仅依赖 `backend/.env`。

| 文件 | 用途 |
| --- | --- |
| `import_all_canon_hubs.py` | 批量获取设定中心及其文章目录，可限定世界和文章数。 |
| `import_aces_and_eights.py` | 整理「死者手牌」设定集及来源。 |
| `enrich_aces_and_eights_entities.py` | 生成档案详情、共同出场与证据。 |
| `build_chronicle_events.py` | 从来源日期标记整理事件。 |
| `export_wiki.py` | 从本地 JSON 生成一个世界的离线维基。无需连接数据库。 |

## 提交约定

1. 从最新 `main` 创建分支，说明对作者操作、旧档案和部署的影响。
2. 数据变更通过世界作用域校验，跨表批量写入共用一个事务。新增时间规则与映射要覆盖两种数据库及回滚。
3. 前端保留工作区深链、键盘操作、无 WebGL 退路及 390 像素布局。新增行为优先测试完整的保存与刷新流程。
4. 不提交数据库、私有备份、模型密钥、抓取缓存和浏览器跟踪文件。公开维基前单独审阅授权和内容。
