# 发布范围与验证｜WYQ · 知阅

本文件描述本公开副本，并非对所有第三方资料授予许可的文件。本地复核日期为 2026-12-24，资料整理日为 2026-12-23。

## 来源和范围

- 发布目录仅包含本项目的 Python、HTML、测试、74 条指南摘要和文档。页面保留独立项目标识；不打包馆方后台代码、登录组件、访问凭据或读者信息。项目维护者已确认本项目使用的官网素材获授权。此确认**不代表馆方为项目背书，也不为第三方单独复用馆方素材授予额外许可**。馆务规则以每条记录所列的官网原文为准。
- 五类资料均在 `guides.json` 中逐项标注官方来源、校区范围和整理日期。50 条分为借还 23 条、开放时间 10 条、座位 5 条、阅览 7 条和办证 5 条。数据为自写摘要和原文核验指纹，不打包官网 HTML 转储。咨询条目中的联系信息为馆方公开业务联系渠道，不是读者数据。
- 前端以公开官网视觉风格为参考，服务端、检索流程和前端交互在项目内实现。来源授权不等于可访问未公开 API，也不放宽证书检查。仅请求本项目白名单内的 HTTPS 地址；不携带登录态，不跟随重定向，不绕过权限。
- 历史教学材料、来源待定的嵌入适配代码、原开发环境及运行数据不在发布文件清单。没有复制旧的教学数据集、mini_rag、retrieval_lab 或 local_embeddings。当前版本采用独立的词组 + 中文二元组 TF-IDF 路由，另有可选本地 BGE/Chroma、Redis、收藏、GGUF 摘录接口；未将旧版 BM25、LSA、RRF 等实现冒充本版能力。
- 学校网页、可选第三方包、模型以及工具各有其条款；本版本只引用其接口，不分发它们。可选依赖分别来自 [redis-py](https://github.com/redis/redis-py)、[Chroma](https://github.com/chroma-core/chroma)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[tokenizers](https://github.com/huggingface/tokenizers)、[NumPy](https://github.com/numpy/numpy)、[llama-cpp-python](https://github.com/abetlen/llama-cpp-python)；浏览器测试可选 [Playwright](https://github.com/microsoft/playwright)。BGE 与任何 GGUF 文件由使用者自行取得并确认适用许可。仓库维护者尚未指定统一的项目开源许可证，不应理解为已授予任意再分发权。

## 可重复的检查

- 本地模块的 Python 离线测试涵盖校区、拒答、来源变化、服务故障、指标、API、模型筛选/回退、记忆过期、收藏隔离和 Redis 客户端契约。无网络、无真实读者资料。
- Node/Chrome：离线浏览器集成测试使用本地合成的馆务证据，覆盖浮窗答复、官方来源链接、选择启用记忆、收藏、刷新恢复及移除，不向外部页面发请求。另提供显式启用的实时官网测试；不把测试数据或过去的统计当作当前可预订席位。
- BGE/Chroma：使用机器上已有的本地 BGE-small-zh-v1.5 ONNX 模型及 Chroma，在新建的临时存储中验证主校区、东校区、威海知识集合及已知指南召回，并独立验证收藏写入与清空。以上是功能冒烟测试，不是检索准确率评估。
- Redis 客户端接口通过替身测试；未在此次发布验证中联调真实 Redis 实例。GGUF 答案的校验和回退使用替身测试，未随项目发布实测权重或保证特定模型的响应质量。
- 发布以逐文件清单为准，不复制 Git 历史、密钥、任何账号登录态、真实读者记忆、缓存、索引、数据库、模型、浏览器或解释器。对文件名与文本进行了常见密钥、邮箱及本机路径检查；自动检查不是安全或法律担保。

## Render 公开演示适配

托管清单、Gunicorn 依赖、WSGI 入口、浏览器本地收藏辅助脚本、测试均不含凭据或机器上的数据。可选模型、向量库和 Redis 未装入免费云实例。公开 API 不接受服务端读者记忆请求；访客的原问题只用于云端内存中的检索，页面已在提交前披露。本轮 24 项 Python 回归测试覆盖新入口及原桌面行为，真实公网运行状况需以实际部署后的外部请求为准。


## 代码授权清理和功能变化（本地修订）

核对对象为当前发布目录。GitHub 对照版本为 [7ffc0f6](https://github.com/wahaha891/bjtu-library-agent/tree/7ffc0f67dceab0ee6110b6761fc3a4e45d55a089)。本地的异常回退、测试和文档修订未推送。以下记录不代替原作者或第三方的授权。

| 移除的文件 | 原有用途和实际影响 |
| --- | --- |
| library_data.py | 移除虚构馆规及其开发、留出评测题。旧教学结果不能用于评价当前指南 |
| library_extra.py | 移除南北馆虚构扩展样例，不再支持该教学语料 |
| mini_rag.py | 移除教学问答命令和提示词模板。正式问答继续通过网页和 API 使用 |
| retrieval_lab.py | 移除教学用 BM25、LSA、RRF、精排对比和命令行评测。现按校区、词组长度和本地二元组 TF-IDF 余弦消歧，无法分辨则拒答 |
| library_knowledge.py | 移除旧 Chroma 同步、排名融合和原文库读取。当前 semantic.py 仅在词组未命中时提议候选，不能跳过官网核验 |
| local_embeddings.py | 移除从跟练启动器提取的编码器。可选语义路径单独处理本机 ONNX 输入与向量，不能沿用旧索引或假定效果等同 |
| library_memory.py | 移除完整问答历史和旧偏好存储，未迁移个人记录。当前 reader_store.py 只保存主题标识和必要的隔离信息 |
| local_qwen.py | 移除自动启动外部推理服务、指定 Qwen 文件及旧提示词生成路径。local_answer.py 通过可选的本地 GGUF 接口仅选择核验摘要中的完整原句 |

上述八个文件来自历史教学或适配路径。原说明引用的 [Adaptive-rag](https://github.com/JEen-wang/Adaptive-rag) 和 [RagLangChainTest](https://github.com/NanGePlus/RagLangChainTest) 仅作为历史出处记录，不再依赖其模块。未发现需随上述八个文件转移的嵌入式版权声明。移除文件不能消除既往分发所需承担的义务，本次未改动 Git 历史。

本地服务入口和检索排序用标准库重写。保留本项目独立编写的官网读取、指纹核对、页面和测试。检查时发现并行版本新增了 semantic.py、reader_store.py、Render 入口、配置和相关测试。它们按项目接口实现，未发现旧教学模块的导入或打包的第三方库源码。保留这些变更及其出处，未独立核实所有贡献者的权属链。项目未选定 LICENSE。公开可读和可自由再分发是两件事。

### 依赖与声明

- 默认本机服务依赖 [Python 标准库](https://docs.python.org/3/license.html)，没有随包分发解释器或 SQLite 二进制文件。
- 可选路径仅导入第三方接口。此前核对的本机 NumPy 2.5.2 元数据为 BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0，ChromaDB 0.5.5 随包为 Apache-2.0，ONNX Runtime 1.20.1 与 1.32.0 为 MIT，tokenizers 0.23.3 元数据标明 Apache 系列。该记录不代表本次使用或锁定这些版本。参阅 [NumPy](https://github.com/numpy/numpy)、[Chroma](https://github.com/chroma-core/chroma)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[tokenizers](https://github.com/huggingface/tokenizers) 各版本的 LICENSE 与 NOTICE。
- [llama-cpp-python](https://github.com/abetlen/llama-cpp-python)、[llama.cpp](https://github.com/ggml-org/llama.cpp)、[redis-py](https://github.com/redis/redis-py) 和 [Gunicorn](https://github.com/benoitc/gunicorn) 的上游采用 MIT 类许可，须按实际版本确认。Render 清单指定 gunicorn 27.0.1，本轮未核实该版本可获取性或生产构建。Redis 服务端的许可与客户端分开。BGE、分词文件、转换后的 ONNX 和 GGUF 权重均未附带，具体模型来源、版本、授权及传递依赖仍需单独核实。
- 浏览器测试使用现有 Node.js、Playwright 和 Chrome。此前本机 Playwright 与 playwright-core 1.62.1 包声明 Apache-2.0。未再分发这些软件。将来若打包依赖、镜像或模型，须逐版本保留适用的许可、版权及通知文件。未给本项目擅自指定许可。

### 最终验证

在发布副本目录中执行以下 PowerShell 命令。最后一条只在明确允许访问官网时运行，使用固定的合成示例，不把问题发送给官网或托管服务。

```powershell
python -B -S -X utf8 -m unittest discover -v
node --check test_ui.cjs
node --check test_ui_offline.cjs
node --check render_memory.js
$env:NODE_PATH="$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules"
node test_ui_offline.cjs
node test_ui.cjs --live
```

24 项 Python 测试通过，包含缺少可选模型时启动、模型输出不匹配回退、语义检索异常、官网变动、记忆隔离及合成 WSGI 请求。三个 JS 语法检查及两套浏览器测试通过。真实官网联测在 2026-12-24 00:18:57（UTC+8）读取到总数 1041、使用 867、差值 174。该差值不保证可预约。未安装 llama_cpp，模型接口只用测试替身核查。未验证真实 BGE、GGUF、Chroma、Redis、Gunicorn 或云端实例，未部署或上传。

另用合成证据对 19 个问法做本地路由抽查，未向外部传送问题。仍需改进时间和业务边界。昨天入馆人数、明日空座会进入当前首页统计，馆际互借逾期费用会误命中普通费率，主馆整体闭馆时间可能只命中自习室。指纹匹配只能证明依据仍在官网，不能证明所选资料适用于问题。这些样例尚未作为通过的回归用例。

## 额外校区资料
新增 24 条已发布资料（威海16、唐山5、雄安3）；原50条动态核验策略保持不变。新增资料不声称每次请求在线核验，不绕过 TLS 或访问个人数据。威海移动网页入口只提供跳转。唐山仅 HTTP 来源，雄安仅建设规划。

新增 campus_access.py：固定公开网址只读、无重定向、按公开字段验证、TLS 不绕过；个人业务只导航，未接入登录或读者私有数据。公开余座不能把首页总差值当作各馆预约名额。
