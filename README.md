# AI Agent 学习助手 Demo

这是一个零依赖的本地 Web Demo，用来展示简历里的 AI Agent 学习助手项目。

## 功能

- 本地课程资料库：SQLite 保存课程、标题和资料内容
- Agent 流程：理解任务、检索资料、组织上下文、生成回答
- Trace 展示：页面右侧展示每一步调用的工具和中间结果
- 资料扩展：可以在页面上添加新的课程资料
- 历史记录：保存最近提问

## 运行

```powershell
python app.py
```

打开：

```text
http://127.0.0.1:8787
```

Windows 也可以直接运行：

```powershell
.\start.ps1
```

如果要接入真实大模型，可以把 `app.py` 里的 `generate_answer` 函数替换为 API 调用，并保留 `search_documents` 和 `build_context` 作为 Agent 的工具层。

## 项目结构

```text
app.py          后端服务、Agent 流程、SQLite 资料库
static/         页面、样式和交互脚本
start.ps1       Windows 启动脚本
```

`agent_learning.db` 会在首次启动时自动创建，不需要提交到 GitHub。
