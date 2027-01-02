# How do you research a project idea?

| Research task | Individual tools | Idea Auto Collector |
| --- | --- | --- |
| Find projects | [GitHub](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories) lets you filter repositories by topic or language. | Search GitHub by keyword and link matching repositories to your idea. |
| Find papers | [Zotero](https://www.zotero.org/support/adding_items_to_zotero) saves papers from the web or imports them by DOI. | Search Crossref by topic and link papers to the same idea. |
| Check activity | [GitHub](https://docs.github.com/en/repositories/releasing-projects-on-github/viewing-your-repositorys-releases-and-tags) shows a repository’s releases and tags. | Review commits and releases across projects on one timeline. |
| Compare projects | [Meld](https://meldmerge.org/help/folder-mode.html) highlights differences between files and folders. | Use the optional local model to find the closest matching modules. |
| Track progress | [Kanboard](https://docs.kanboard.org/v1/user/boards/) lets you move tasks between columns. | Move ideas, projects and papers through stages on a local board. |

The links describe one example per task. The products have other features too. Idea Auto Collector queries GitHub and Crossref directly. Zotero, Meld and Kanboard are independent examples.

The [collector’s search and storage flow](ARCHITECTURE.md#runtime-flow) keeps the original links when you change keywords. [Local comparison](ARCHITECTURE.md#association-and-model-requests) uses RepoSim4Py and requires a separate encoder. Its scores measure similarity, so review the implementation before reusing code.

## 有了一个想法，怎么持续跟进？

| 调研任务 | 常用工具 | Idea Auto Collector |
| --- | --- | --- |
| 查找项目 | 在 **GitHub** 按主题或编程语言筛选仓库。 | 用灵感的关键词搜索 GitHub，把匹配的仓库关联到这条灵感。 |
| 检索论文 | 用 **Zotero** 保存网页上的论文，或用 DOI 导入文献。 | 按主题检索 Crossref，把论文和仓库关联到同一条灵感。 |
| 查看更新 | 在 **GitHub** 查看单个仓库的版本和标签。 | 打开时间轴，查看多个项目的提交和版本发布记录。 |
| 比较项目 | 用 **Meld** 并排查看文件和目录的差异。 | 配置本地模型后，按相似度列出与候选项目最接近的模块。 |
| 记录进度 | 在 **Kanboard** 拖动卡片，切换任务阶段。 | 在本地看板上分别标记灵感、项目和论文的跟进阶段。 |

上表按任务举例，英文表格中的工具名称链接到各自的官方文档。本项目直接查询 GitHub 和 Crossref，Zotero、Meld 和 Kanboard 是用于对照的独立工具。模块相似度需要另行配置 RepoSim4Py 编码器。判断代码能否复用时，还需要查看具体实现。
