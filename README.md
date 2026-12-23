# WYQ · 知阅｜北京交通大学图书馆智能体

作者：王元青。独立的本地学习项目，**不是北京交通大学图书馆官网**。请以[馆方通知](https://lib.bjtu.edu.cn/)为准。

输入“主校区图书如何续借？”，选择校区并同意本次访问。系统在本机检索已有指南，再访问对应的公开栏目核对原文。找到证据才显示回答、来源和抓取时间；官网不可用、不匹配或无证据时明确提示“未能查询到相关信息”。不提供代预约、账号查询或无限制的官网搜索。

**本机使用优先。** 不希望联网发送问题时，直接运行下方本机版。本机问答不会将问题交给云服务，核验只读取固定的官网公开页面。下述 Render 入口属于另一种运行方式，会把提问发送到托管服务器。本轮没有部署或验证线上实例。

## 云端分享（Render 免费演示版）

[使用自己的 Render 账户部署](https://render.com/deploy?repo=https://github.com/wahaha891/bjtu-library-agent) · [Render 免费实例说明](https://render.com/docs/free)

仓库的 `render.yaml` 只定义一个 **Free** Python Web Service，不创建数据库或付费磁盘。部署按钮是创建入口，不是一个已上线的访问地址。部署成功后请使用 Render 实际分配的 HTTPS 地址；免费服务闲置 15 分钟后休眠，首次访问可能需等待，文件不持久，不适合作生产服务。

云端入口 `render_app.py` 供 Gunicorn 使用：同一域名提供网页、`/ask`、`/api/search`、`/api/metrics`；`/healthz` 是不访问馆方的存活检测。Render 注入 `PORT` 和 `RENDER_EXTERNAL_HOSTNAME`。仅接收本服务域名的同源 JSON 请求，并限制请求大小、总速率和并发访问官网的数量。限流可能返回 HTTP 429。来源有变、访问超时或无法核验时明确不作答，不把网站能打开当作实时数据可用的证据。

**功能差异与隐私：** 访客勾选同意后，原始问题会通过 HTTPS 发给 Render 上的问答服务，仅在进程内处理；应用不记录请求正文，也不向馆方传送提问原文。托管商可能留有自己的网络访问日志。云端启用标准库检索和实时证据核验，不提供 BGE、GGUF、Redis 或共享收藏数据库。收藏存在各访客自己的浏览器，近期查询只保留馆务主题，不保留原问题。使用全部可选后端请运行下述本机版。不要向公开演示提交姓名、学号或密码。

## 快速运行

默认只需 Python 3.10+ 的标准库，无需 API Key、模型、Redis 或第三方包。

    python -B -X utf8 library_web.py --no-open

打开 <http://127.0.0.1:8764/>，点击右下角“知阅助手”。不带 `--no-open` 时会尝试打开浏览器；Ctrl+C 停止。端口已占用时，请勿同时启动多个副本。服务只监听本机，**不适合直接部署到公网**。

## 功能与代码

| 功能 | 实现与边界 |
|---|---|
| 馆务问答 | `library_bjtu.py` 按校区过滤主题，词组匹配后用中文二元组 TF-IDF 与余弦相似度消歧；证据不足时不作答。默认是检索式问答，不是大模型自由生成。 |
| 可核验资料 | `guides.json`：74 条自写摘要（原 50 条实时校验指南及 24 条额外校区资料），含借还、开馆、座位、阅览、办证五类；每条带来源及适用范围，原 50 条含人工核验日期和依据指纹；额外校区使用有日期的发布摘要。`official.py` 从预设公开 HTTPS 页面定位栏目并核对片段。片段匹配不代表整页从未变动。 |
| 首页指标 | `/api/metrics` 读取官网给出的已用座位、总座位和可识别的累计入馆数；仅在数值合理时给出座位差值。不是预约余量，官网未注明校区、范围和采样时间时不推断。 |
| 本地向量检索 | `semantic.py` 用用户自备的 BGE ONNX 文件编码，按校区分开 Chroma 知识集合；只有未命中基础词组且向量结果足够明确时才作为候选。仍须通过同一官网证据核验。阈值属于启发式规则，不是准确率保证。 |
| 可选本地模型 | `local_answer.py` 经 llama-cpp-python 调用自备 GGUF 模型，从已核验的摘要里挑一句。只有与原句逐字匹配才采用，同时保留完整依据；模型不可用则回到摘要。原始提问不交给模型，不调用在线推理 API。 |
| 短期记忆与收藏 | 面板中勾选“启用本机记忆”后可记录、收藏、移除、清空主题。记录按浏览器读者标识、标签页和校区隔离，最多最近 12 条，30 分钟过期；默认内存，支持本地 Redis。收藏按读者及校区隔离，跨刷新保留，默认 SQLite，也可使用独立 Chroma 收藏集合。只存已核验主题编号，不存问题或答案原文，不把读者记忆混入馆务知识。 |
| 界面和 API | `library.html` 为响应式首页、搜索和悬浮问答面板；`library_web.py` 提供本机接口，检查 Host、Origin、JSON 类型和消息大小。关闭回答面板不等于删除已选保存的收藏。 |

校区：主校区、东校区、威海、唐山研究院及雄安建设。后 3 项的新增条目明确标为已发布资料（非实时），不套用北京借阅规则；威海公开索引摘要注明直接访问的证书域名不符，不绕过验证。唐山 HTTP 通知仅供参考；雄安仅建设信息。威海移动网页入口非授权 API，不代登录。

### 可选后端

以下功能由使用者自行准备依赖和服务；仓库不包含模型权重、运行库或数据库。各参数可组合。单独启用 `--bge` 时，Chroma 用于知识索引；要让收藏也使用 Chroma，还需显式加 `--chroma`。

    python library_web.py --redis
    python library_web.py --chroma
    python library_web.py --bge "<含 tokenizer.json 和 BGE ONNX 的本地目录>" --chroma
    python library_web.py --model "<本地模型文件.gguf>"

- `--redis`：需要可导入的 `redis` 客户端和监听 127.0.0.1:6379 的 Redis 服务。不含 Redis 服务器或自动安装脚本。
- `--chroma`：需要 `chromadb`；`--bge` 还需要 `numpy`、`onnxruntime`、`tokenizers` 及 BGE-small-zh-v1.5 兼容文件。支持目录下的 model_optimized.onnx、model.onnx 或 onnx/model.onnx，使用本地 CPU。请勿将第三方模型文件提交到仓库。
- `--model`：需要 `llama_cpp`（llama-cpp-python）及兼容的 GGUF 权重。不下载模型、不调用外部推理接口。模型收到的是已匹配的主题词和已核验摘要。仅当摘要有多个完整句子且返回其中一句时才显示模型辅助摘录，并保留完整摘要。否则使用检索摘要。
- Windows 运行数据写入当前用户的 LocalAppData/BJTU-Library-Agent-Release；其他系统默认写入用户主目录下 .local/share/BJTU-Library-Agent-Release。单独启用 BGE 或 GGUF 时，加载失败会回退基础检索。显式要求 Redis 或 Chroma 收藏时，后端缺失可能阻止启动，避免静默切换存储位置。读者浏览器标识只是本机隔离手段，不是互联网账号认证。

### 本机 API

POST 请求均要求请求头 `Content-Type: application/json`、`Origin: http://127.0.0.1:8764`，且 JSON 内显式传 `consent: true`。网页访问、展开和输入本身不会自动请求官网。馆务查询只发往预设公开栏目，不发送原问题、账号、Cookie 或收藏。不要输入密码、学号等个人信息。

- `POST /ask` 或 `/api/search`：如 `{"campus":"main","question":"图书如何续借？","consent":true}`。校区可选 main/east/weihai/tangshan/xiongan。成功返回答案、主题、引用和核验时间。HTTP 200 不代表找到答案，应同时检查 status。
- `POST /api/metrics`：`{"consent":true}`。官网失效或字段不明确时返回不可用状态，不能沿用上次的数字。
- `POST /memory`：另需 reader、tab（两个 UUID）、campus、action；visit/save/forget 需 topic（已核验回答的主题编号）。list 列出当前范围，clear 清除当前标签页的最近记录，reset 同时清除该校区收藏；不会访问官网。

### 回答模式

馆务问答的 `mode=retrieval` 表示检索摘要，`mode=model_extract` 表示本地模型辅助摘录。两种模式都用 `refs` 保留核验摘要。基础词组检索只在同等长度候选之间用 TF-IDF 排序，仍并列就请求澄清。官网无法核验时不调用模型。首页数值由解析器直接计算。

## 测试

    python -B -S -X utf8 -m unittest discover -v

已装 Node.js、Playwright 和 Chrome 且 8764 端口空闲时：`node test_ui_offline.cjs` 使用合成证据页面，在真实浏览器中测试已核验回答、来源与收藏；`node test_ui.cjs --live` 会访问馆方公开站点并验证桌面/移动界面，结果受官网状态影响。真实用户数据不用于测试。参见 [发布审计](AUDIT.md) 了解核验范围和许可边界。
