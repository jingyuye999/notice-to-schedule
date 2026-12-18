# AGENTS.md — 给 AI 编程助手的项目说明

## 项目是什么

“通知转日程”：把课程群通知解析成可确认的个人日程。Python + Flask，无数据库。
规格见 `docs/spec.md`，以它为准；超出范围先问我，不要自行加功能。

## 目录与职责（不要越界）

- `core/models.py`：数据结构和校验，纯 Python；禁止 import flask。
- `core/store.py`：JSON 读写、排序、去重、删除。
- `core/llm.py`：模型调用与模型输出解析；`llm` 必须可以注入。
- `app.py`：只做 HTTP 路由、参数解析、错误映射，返回 JSON/页面。
- `templates/`、`static/`：中文页面和原生 JS；只通过 `/api/...` 与后端交互。
- `tests/`：pytest；测试不得联网。

## 规则

1. 新功能先写失败测试，再写实现；修 bug 先写能复现的失败测试。
2. 用户输入、模型输出都视为不可信数据，先过 `validate_*`。
3. 密钥只从环境变量读取；不读取、不打印 `.env`；不把密钥写进日志。
4. 不新增 `requirements.txt` 之外的依赖；需要先问。
5. 不要修改、删除或跳过已有测试来让测试通过。
6. 不实现 spec 之外的功能；不做账号、数据库、OCR、推送、导出 .ics。
7. 模型输出不得直接拼 HTML；不使用的字段不要渲染。
8. 模型返回的 `evidence` 必须能在通知原文中找到；找不到就拒绝。

## 常用命令

- 安装：`python -m pip install -r requirements.txt`
- 运行：`python app.py`（打开 http://127.0.0.1:5000）
- 测试：`pytest -q`
- 可选本地模型：`ollama serve`
