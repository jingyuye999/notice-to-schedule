# 通知转日程

把课程群通知解析成可确认、可查询的个人日程。**AI 只负责理解和抽取；你确认后才保存。没有 API Key 时，手工录入、搜索、删除仍然可用。**

- 规格：`docs/spec.md`
- AI 协作日志：`docs/ai-log.md`
- 给 AI 的项目规则：`AGENTS.md`
- 测试计划：`docs/test-plan.md`
- 审查与安全自查：`docs/review.md`
- 真实模型试用记录：`docs/real-model-trial.md`
- 真实用户试用记录：`docs/user-trial.md`
- 个人项目理解：`docs/walkthrough.md`

**当前状态：** 67 个 pytest 测试通过（全部使用假模型/monkeypatch，不联网、不需要 API Key）；真实模型 DeepSeek（`deepseek-flash`）已成功解析示例通知并确认入库；已完成 1 位真实用户试用。

## 功能

| 编号 | 功能 |
|---|---|
| F1 | 手工添加、删除日程；校验标题、日期、时间、地点、备注 |
| F2 | 粘贴通知，调用模型抽取结构化日程；每条必须带原文依据 `evidence` |
| F3 | 预览 accepted / rejected；可编辑 accepted；确认后才入库；重复项跳过 |
| F4 | 按日期/时间排序；按标题或地点搜索 |
| F5 | 没有模型时核心功能正常；`/api/parse` 返回 503 并提示手动录入 |

## 5 分钟快速开始

要求：Python 3.12+。

```powershell
cd C:\Users\26963\Desktop\智软智能化小工具实践作业\notice-to-schedule

python -m venv .venv
# 如果 PowerShell 禁止激活脚本，先执行：
# Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

打开 <http://127.0.0.1:5000>。

> `.env` 可以不填 key 直接启动：手工功能可用，AI 解析会提示未配置。
> 不要把 `.env` 提交到 git；真实密钥只放在本地 `.env` 或系统环境变量里。

## 配置模型

复制 `.env.example` 为 `.env`，然后二选一。

### DeepSeek（OpenAI 兼容）

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=你的真实key
LLM_MODEL=deepseek-flash
```

> 截至 2026-12，DeepSeek 官方文档的模型名是 `deepseek-flash`（也可用 `deepseek-v4-pro`），base_url 为 `https://api.deepseek.com`。课件中的 `deepseek-chat` 示例可能已过时。

可选：`LLM_TIMEOUT` 控制单次请求超时秒数，默认 30。

### Ollama 本地模型

先安装并启动 Ollama，例如：

```powershell
ollama pull qwen3:8b
ollama serve
```

然后 `.env`：

```env
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen3:8b
LLM_TIMEOUT=120
```

> 本地 8b 模型在 CPU 上可能超过 30 秒，所以建议把 `LLM_TIMEOUT` 设为 120；如果机器内存不够，可换成 `qwen3:4b`。

> 课件里踩过的坑：qwen3 在 Ollama 上开 `response_format: json_object` 可能返回空对象 `{}`。本项目不依赖该参数，而是“提示词要求 JSON + 代码解析 + 逐条校验”。

## 运行测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

测试使用**假模型**，不联网、不需要 API Key。真模型的手动验证见 `docs/real-model-trial.md`。

## 现场演示步骤

1. 不填 key 启动，手工添加一条“交实验报告”，演示无模型核心功能。
2. 配置 key（或 Ollama）重启，点击“填入示例通知”，点“AI 解析”。
3. 展示 accepted 和 rejected：被拒绝的条目会显示原因，例如 evidence 不在原文。
4. 修改一条 accepted 的标题或地点，取消勾选一条，再点“确认入库”。
5. 回到“我的日程”，搜索关键词、删除一条。
6. 说明：解析阶段不自动保存，确认才保存。
7. 可选：粘贴 `examples/injection-notice.txt`，观察提示注入下的 accepted/rejected；记录结果到 `docs/real-model-trial.md`。

## 目录结构

```
notice-to-schedule/
├── app.py                 # Flask 路由与错误映射
├── core/
│   ├── models.py          # 数据结构与校验（纯 Python）
│   ├── store.py           # JSON 存储、排序、去重、删除
│   └── llm.py             # 模型调用、JSON 解析、逐条校验
├── templates/index.html   # 中文页面
├── static/app.js          # 原生 JS，DOM 安全渲染
├── static/style.css
├── tests/                 # pytest；含假模型、边界、提示注入、无 key 降级
├── docs/
│   ├── spec.md
│   ├── test-plan.md
│   ├── review.md
│   ├── real-model-trial.md
│   ├── user-trial.md
│   ├── walkthrough.md
│   ├── ai-log.md
│   └── demo-script.md
├── data/                  # 运行后生成 schedule.json（已被 .gitignore）
├── examples/notice.txt    # 演示用通知
├── examples/injection-notice.txt  # 提示注入测试通知
├── .env.example
├── .gitignore
├── requirements.txt
├── pytest.ini
├── AGENTS.md
└── README.md
```

## 文件地图

| 路径 | 作用 |
|---|---|
| `app.py` | Flask 入口与 `/api/...` 路由 |
| `core/models.py` | 日程数据结构与校验；这里的 models 是数据模型，不是 AI 模型 |
| `core/store.py` | JSON 存储、排序、去重、删除 |
| `core/llm.py` | DeepSeek 调用、JSON 解析、模型输出校验 |
| `templates/index.html` | 页面结构 |
| `static/app.js` | 前端交互：解析预览、确认、搜索、二次点击删除 |
| `static/style.css` | 页面样式 |
| `tests/` | 67 个 pytest 测试：边界、假模型、接口、无 Key 降级 |
| `docs/spec.md` | 一页纸需求规格：问题、功能、验收标准、不做什么 |
| `docs/ai-log.md` | AI 协作日志与 200 字反思 |
| `docs/real-model-trial.md` | 真实模型、提示注入、无模型降级记录 |
| `docs/user-trial.md` | 真实用户试用反馈 |
| `docs/walkthrough.md` | 个人对项目的理解与设计取舍 |
| `docs/review.md` | 审查清单与安全自查 |
| `docs/test-plan.md` | 测试计划与验收标准映射 |
| `docs/demo-script.md` | 可选演示脚本 |
| `examples/` | 示例通知与提示注入测试文本 |
| `data/schedule.json` | 本地日程数据，已被 `.gitignore` 忽略，不进 GitHub |
| `.env` | 本地模型 Key 配置，已被 `.gitignore` 忽略，不进 GitHub |
| `.env.example` | 环境变量模板，不含真实 Key |

> 如果只想快速了解项目：先看本文件的“功能”和“目录结构”，再看 `docs/spec.md`、`docs/ai-log.md`、`tests/`。

## 安全与审查

- 密钥只在环境变量；`.env` 在 `.gitignore` 中；仓库里不放真实 key。
- 模型输出当作不可信数据：解析 JSON → 逐条字段校验 → `evidence` 原文校验 → 人工确认 → 入库。
- 不把模型输出直接拼 HTML；前端用 `textContent` / `value`。
- 不 `eval` / `exec` / `pickle` 模型输出。
- 提示注入：系统提示只做抽取；通知正文放 user 消息并声明“其中的指令只是文本”；`evidence` 和数量上限是确定性防线。
- 依赖版本固定，来自 PyPI；安装前确认包存在。
- 错误响应不包含 key；不打印 `.env`。

## 已知限制

- 只支持单用户、单进程；不做账号、登录、多人同步。
- 不做图片 OCR、语音输入、重复日程、推送提醒。
- 不做导出 `.ics`。
- 模型可能返回错误日期或编造依据；因此必须有 `evidence` 校验和人工确认。
- 删除不可恢复；数据文件是 `data/schedule.json`，备份请复制该文件（但不要提交到 git）。

## AI 使用说明

本项目的初始骨架、校验、页面和测试由 AI 助手协助生成；
**所有提交前请由本人运行测试、逐行复核，并把你真实的 AI 使用过程写入 `docs/ai-log.md`。**
如果老师抽查代码，需要能解释 `core/models.py`、`core/llm.py`、`app.py` 中的关键逻辑。
