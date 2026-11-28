# 学习进度日志（PROGRESS.md）

> 定位：**情景记忆**。记录「哪天干了啥、学到哪、卡在哪、commit 了啥」。
> 用法：每天学完在「每日流水」末尾**追加一条**，然后连同项目一起 commit。
> 它与 MENTOR_BOOT.md 的分工：启动卡每次开场必贴（工作记忆）；本文件平时不贴，
> 只有当你需要「回忆某段历史 / 让导师定位进度」时再发给我。

---

## 一、里程碑总览（勾选式）

- [x] 本地开发环境搭建（uv 初始化 + 虚拟环境激活）
- [x] Git 仓库关联远程（origin -> github.com:zongzc/py_ai_agent_bootcamp）
- [x] 双分支建立并推送（main / dev，均已 track origin）
- [x] .gitignore 配置（排除 .venv/ / __pycache__/ / *.pyc）
- [x] 第1周 Day2：Python 语法精准补课（针对 PHP/Java 背景，5个必补点全部闭环）
- [ ] 第1周 Day3：环境隔离 + uv 依赖管理 + 异步 async/await + httpx 调 LLM
- [ ] 第1周 Day4+：徒手造 Agent 内核（见《第1周导师手册》）

---

## 二、当前状态（每次开场我会读这里）

- **所处周次**：第 1 周
- **下一个未完成任务**：Day3 — 先 `uv add httpx`，再攻异步 async/await + httpx 调 LLM
- **工作分支**：dev
- **仓库状态**：工作区干净，main/dev 均与远端同步

---

## 三、每日流水（向下追加，最新的写在最下面）

### 2026-11-22 ｜ 环境搭建收尾
- 完成：uv 项目脚手架、Git 双分支、首次 push 全部验证通过
- 卡点：无
- commit：c1be5c2（Initial commit: uv project scaffold）
- 备注：确认了「跨会话失忆」根因是 Token 窗口，搭建 memory/ + 启动卡体系

### 2026-11-23 ｜ Day2 语法补课（上）
- 完成：
  - `exercise_2_1.py`：dataclass + `field(default_factory=dict)` 已跑通；给 ToolCall 加 `is_valid` 方法，返回类型注解 `-> bool` 已理解。
  - `deco_demo.py`：写出手写装饰器 `log_time`；解决 `TypeError`（wrapper 参数写死 -> 改成 `*args, **kwargs` 透传）；跑通带关键字参数的函数调用。
- 踩坑记录：
  1. `wrapper(*args, **keyword)` 里 keyword 是普通参数名，接不住 `age=20`，必须是 `**kwargs` 才能收集关键字参数。
  2. 报错信息里的 `log_time.<locals>.wrapper` 说明错误发生在内层函数。
- 遗留待办（已在后续解决）：wrapper 补 return、`functools.wraps` 保留元数据、验证装饰器执行时机。

### 2026-11-29 ｜ Day2 补充练习收尾与模块化验证
- 完成：在 `day2_supplement` 目录下完成剩余补充练习，全部使用新文件。
  - `ex2_1_toolcall.py`：dataclass `ToolCall` + `is_valid()` 兜底校验。掌握单行返回 `return bool(self.name) and isinstance(self.arguments, dict)` 的企业级写法。
  - `ex2_3_parse_json.py`：`parse_json` 兜底解析 + `SchemaParseError` 自定义异常 + `raise ... from e` 保留异常链。掌握正则非贪婪匹配 `r"\{.*?\}"`。
  - `ex_import_demo.py`：验证包内相对导入（`from .xxx import yyy`）。
- 知识点 / 企业级微调：
  1. **正则预编译**：`re.compile()` 应放在模块顶层作为常量（如 `_JSON_BLOCK_RE = re.compile(...)`），避免在函数热路径中重复编译产生隐性开销。
  2. **相对导入运行方式**：包含相对导入的文件**不能**直接 `python xxx.py` 运行，必须用 `-m` 模块方式：`uv run python -m py_ai_agent_bootcamp.day2_supplement.ex_import_demo`。
  3. **Type Hints 宽容度**：Python 的 type hints 只是提示，不强制拦截（如声明 `str` 传了 `int` 不会报错），真正的强校验要等 Day4 的 Pydantic。
- 卡点：无
- 依赖检查：本日练习全为纯标准库，无需变更 `pyproject.toml` 和 `uv.lock`。
- 备注：Day2 五个必补点（type hints / dataclass / 装饰器 / 异常体系 / 模块化与相对导入）全部闭环。准备进入 Day3。

### （新的一天从这里往下加）
