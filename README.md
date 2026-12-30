# Nexus-Lore · 角色设定引擎

为长篇小说、跑团和共享设定集准备的本地工作台。每个世界拥有自己的来源文章、人物档案、时间线、关系图和一致性检查结果。手工编写、查阅、导入和导出均可离线使用。接入模型后，可以把草稿整理成待核对的设定与事件。

![回声群岛示例工作区](docs/workspace.png)

## 启动工作台

安装 Python 3.11 或 3.12 和包含 npm 的 Node.js 22.12 或更高版本。在项目根目录运行以下命令。

```bash
python run.py --setup
```

它会在项目内建立 Python 虚拟环境，安装依赖，构建前端并启动前后端。首次安装需要联网。之后运行 `python run.py` 即可。Windows 也可以双击 `Nexus-Lore.cmd`。打开 [世界库](http://127.0.0.1:3000)，按 `Ctrl+C` 关闭两个服务。

- 想先检查环境，可运行 `python run.py --setup --check`。已完成构建时用 `python run.py --check`。自检使用内存数据库，检查首页与 API 代理后退出。
- 本地默认数据库是 `backend/data/dev.db`。升级前请停服并备份整个 `backend/data/` 目录，或先导出 JSON。启动时自动补建缺少的表和索引，不会自动导入示例。
- 工作台没有账户与权限系统，适合可信单机环境。默认仅监听本机地址。后端交互文档位于 [FastAPI 文档](http://127.0.0.1:8000/docs)。
- 修改前端源码或依赖后重新执行 `python run.py --setup`。热更新开发、测试和 PostgreSQL 配置见 [开发指南](CONTRIBUTING.md)。

## 用「回声群岛」试一次

1. 在世界库新建一个空世界，进入「导入与导出」，选择「预览示例」。[示例备份](frontend/public/examples/echo-isles.json)包含 1 篇来源、5 项设定、4 条关系和 2 个事件。
2. 选择「覆盖匹配项」，勾选同时导入世界资料，生成预览并核对目标。点击「确认导入」后，进入「世界总览」查看故事纲要。仅试用资料时也可以保留默认的「跳过重复」策略。
3. 按 `Ctrl+K` 或 `⌘K` 查找「林清」，查看人物小传、相关事件和出处。进入「关系图」后可切换实体关系、故事脉络和全部网络。点击节点名称打开详情，或使用列表编辑关系。没有 WebGL 2 时自动切换到列表。
4. 打开「时间线 → 时间确认」，核对原文中的「三年后」和锚点。确认后日期为 `1891-04-16`，可随时还原原始表述并重审。
5. 运行「设定检查」核对疑似重名、引用失效、时间倒置、角色死后行动等问题。每项都能定位、标记解决或重新打开。相同问题再次检查时保留处理决定。
6. 在「导入与导出」下载 JSON 备份或可离线阅读的维基 ZIP。若想体验整批撤销，请在第 2 步后立即试用。第 4 步的人工改动会受到保护。

## 整理自己的草稿

「来源文章」支持录入正文、原文链接和 UTF-8 文本或 Markdown 文件。在「来源文章」可按标题或正文检索，点击命中结果会定位原句。篇内用 Enter 和 Shift+Enter 在匹配处间切换。可以从来源详情手动新建人物和事件，也可以从「设定库 → AI 提取」直接粘贴草稿。

- 人物小传覆盖别名、身份、外貌、性格、动机、内在冲突、能力与局限、说话方式和人物弧光。可以关联势力、其他角色、原型、承载故事与证据。
- 流式提取时能看到分段进度和实时输出，可取消。核对预览，勾选需要的条目，再点「确认入库」。同名同类设定保留作者已填文本。模型给出的引文须能在输入正文中逐字找到。
- 日期可精确到年、月或日，也可以暂留「次日」「三个月前」「三年后」。系统根据事件名和同一来源的叙述顺序建议锚点。日期精度不足时可手填。锚点改变或删除后，相关事件提示复核，保留上次确认日期。
- 单篇文件上传上限为 12 MiB，单次 AI 输入上限为 250,000 个字符。模型生成的内容仍需要作者确认。

### 可选的模型设置

本地模式读取 `backend/.env`，可以从 [配置样例](backend/.env.example) 复制。环境变量优先，修改后重启服务。进入「设置」测试连接。

| 服务 | 配置方式 |
| --- | --- |
| Ollama | 默认访问 `http://localhost:11434`。`AI_MODEL=auto` 在只有一个可识别的本地模型时自动选用。安装了多个模型时填写 `ollama list` 中的模型名。 |
| OpenAI | 设置 `AI_PROVIDER=openai`、`AI_ENDPOINT=https://api.openai.com/v1`、`AI_MODEL` 和 `AI_API_KEY`。 |
| DeepSeek | 设置 `AI_PROVIDER=deepseek`、`AI_ENDPOINT=https://api.deepseek.com`、`AI_MODEL` 和 `AI_API_KEY`。 |

模型需要支持流式响应和 JSON 输出。提取时，所选正文将发送至所配置的服务。处理未公开材料前请核对地址、模型和数据使用权限。不要在前端配置或提交密钥。协议实现参考 [Ollama Chat](https://docs.ollama.com/api/chat) 和 [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat)。

## 备份、恢复和撤销

| 操作 | 结果 |
| --- | --- |
| 当前世界或全部世界 JSON | 包含原始正文、设定、事件、关系和检查结果。模型配置及本机撤销历史不进入备份。请妥善保管文件。 |
| 选择备份 | 兼容 0.2 的无版本号备份和 0.3 的 v2 文件。单次选择一个来源世界导入当前世界，浏览器支持最大 160 MiB 的备份。要独立恢复，请先新建空世界。 |
| 跳过重复 | 只新增未匹配记录。 |
| 补全空白 | 保留已有值，填补缺失字段并合并列表。不同版本的来源正文不会自动拼接。 |
| 覆盖匹配项 | 替换匹配行，保留备份中没有的本地记录。世界名称、简介、纲要与来源需另行勾选，目标世界 ID 和标识保持不变。 |
| 撤销 | 从最近一次开始撤销导入或 AI 入库。若之后编辑过该世界，系统会拒绝覆盖后续成果。此时可将备份导入另一个空世界进行比对。 |

预览只读。确认时重新检查文件、策略与目标世界的状态。旧预览失效时需重新预览。跨世界恢复会重映射引用，不会移动原世界记录。多世界备份可按世界逐一恢复，完整保留本机历史需要备份数据库本身。

## 离线维基和发布

在当前世界下载维基 ZIP，解压后双击 `index.html`。页面使用相对链接，包含设定、人物小传、背景、时间线、关系和来源标题与链接。来源正文、证据摘录、检查结果及导入历史不会直接写入维基。公开前仍须检查人物档案、摘要、网址及可能的剧透。

也可在已安装后端依赖的虚拟环境中从 JSON 生成站点。输出目录必须为空。单世界备份可省略 `--world`。

```bash
python backend/scripts/export_wiki.py frontend/public/examples/echo-isles.json --world echo-isles --out wiki-site
```

如需发布到 GitHub Pages，请先在本地审阅页面，再将审阅通过的静态文件放在仓库根目录 `wiki-site/` 并提交。按 [GitHub Pages 自定义工作流指南](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) 将仓库 Pages 来源设为 GitHub Actions。手动运行 [Publish reviewed wiki](.github/workflows/wiki-pages.yml) 并勾选确认。工作流只打包该目录内允许的文件。仓库推送不会触发维基发布。

## Docker Compose

安装 Docker Engine 和 Compose。首次运行可从 [.env.example](.env.example) 复制根目录 `.env`，设置 URL 安全的数据库口令和模型服务地址。已初始化的数据库卷应继续使用原有凭据。

```bash
docker compose up --build -d
docker compose ps
```

访问 [本地工作台](http://127.0.0.1:3000)。Compose 使用独立的 PostgreSQL 16 数据卷 `pgdata`，不会自动读取本机 SQLite。容器默认通过 `host.docker.internal:11434` 连接宿主机 Ollama，可用 `DOCKER_AI_ENDPOINT` 修改。停止服务用 `docker compose down`，保留数据卷。

## 开发与许可

- [架构与数据约定](docs/architecture.md) 说明工作区隔离、提取协议、时间规则、导入与回滚。
- [贡献指南](CONTRIBUTING.md) 列出测试命令和已有文章整理脚本。代码采用 Nuxt 4、Vue 3、TypeScript、Three.js、FastAPI、SQLAlchemy Async 与 Pydantic。
- 代码采用 [MIT License](LICENSE)。第三方文章和素材保留各自的授权条件，发布前请核对出处和许可。
