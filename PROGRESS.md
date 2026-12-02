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
- [x] 第1周 Day3：异步 async/await + httpx.AsyncClient 连接复用 + gather 并发 + 指数退避重试（本周最大坎，已闭环）
- [ ] 第1周 Day4：Pydantic v2 结构化输出（工具 Schema + 脏数据防御）
- [ ] 第1周 Day5-7：徒手造 Agent 内核（见《第1周导师手册》）

---

## 二、当前状态（每次开场我会读这里）

- **所处周次**：第 1 周
- **下一个未完成任务**：Day4 点① —— 先 `uv add pydantic`，再用 Pydantic 把 LLM 脏文本洗成强类型对象
- **工作分支**：dev
- **仓库状态**：Day3 代码已 commit & push dev；工作区干净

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

### 2026-12-02 ｜ Day3 异步 + httpx + 失败重试（本周最大坎，已闭环）
- 完成：
  - 点① async/await 最小骨架：四步教学（sync → async → await → 事件循环），理解协程「IO 等待期转移控制权、CPU 不闲着」的调度本质。
  - 点② `asyncio.gather` 并发请求：串行 vs 并发耗时对比实测（并发显著小于串行）；验证 gather「返回顺序 = 传入顺序」的契约（这是 Day5 敢并发调多工具并按索引取值的底气）。
  - 点③ `httpx.AsyncClient`：连接复用（内部连接池，TCP+TLS 握手只做一次）、`async with` 异步上下文管理器；理解「一个 client 贯穿整个 Agent 会话」的意义。
  - 点④ `fetch_with_retry` 失败重试 + 超时兜底：
    - 指数退避 + 抖动：`delay = base_delay * (2 ** attempt)` + `jitter = random.uniform(0, delay * 0.3)`；实测 base_delay=0.5 时重试间隔落在 0.6s / 1.3s 理论区间。
    - 只重试暂时性故障（Timeout / ConnectError / 429 / 502 / 503 / 504），400/401/404 绝不重试。
    - `max_retries=2` 对应 3 次尝试（retry count 不等于 attempt count）。
- 踩坑记录（最有价值的四条工程教训）：
  1. **Future/Task 必须 await**：`asyncio.gather(...)` 不加 `await` 返回的是「待办凭证」`_GatheringFuture`，对它做下标访问报 `TypeError: not subscriptable`；且未 await 会导致里面的异常「never retrieved」。
  2. **资源生命周期约束**：`async with` 退出即关闭 client；协程若没在块内 await 完，会撞 `RuntimeError: Cannot send a request, as the client has been closed.`——异步任务的生命周期必须在资源生命周期之内。
  3. **超时绑在 client 上，不是绑在函数上**：把 `timeout=0.001` 套到共用的正常请求 client 上，会把本该成功的 `/ok` 也亲手超时掉；正确做法是正常请求给宽超时（5s），单独新建一个「手抖 client」（0.001s）专门制造失败。
  4. **async 内禁同步阻塞**：`time.sleep()` 会卡住整个事件循环，并发全废；必须用 `await asyncio.sleep()`（本次仅口述要点，实操留待 Day5 复用）。
- 知识点 / 概念答疑：
  1. **两个 None 的区别**：`last_exc: Exception | None = None` 里，`Exception | None` 是给 IDE/mypy 看的**类型注解**，`= None` 是给解释器执行的**运行时赋值**；显式赋 None 是为了防御 `max_retries=0` 时末尾 `raise last_exc` 触发 `UnboundLocalError`。
  2. **ConnectTimeout vs ReadTimeout**：前者卡在三句手/TLS（门没进去），后者卡在连上后等响应（进去干等）；`ConnectTimeout` 是 `TimeoutException` 子类，所以 `except TimeoutException` 能一网打尽子类。
  3. **退避数学直觉**：指数（1→2→4）匹配服务端恢复概率曲线，比线性/固定间隔更合理；抖动取 `delay×0.3` 是 AWS/gRPC 推荐经验值，既分散重试时间点又不显著拉长单次等待。
- 卡点：一度误把极短超时套到共用 client，导致「成功: /ok」没出现——已理清「宽窄超时分离」修法。
- 依赖：`uv add httpx`，`pyproject.toml` dependencies = `["httpx>=0.29.0"]`，`uv.lock` 同步。
- commit：feat(day3) async/await + httpx + 指数退避重试完整闭环（hash 提交后回填：__________）
- 备注：Day3 正式闭环，async/httpx/重试是 Day4 Pydantic 与 Day5 Agent 内核的全部前置地基。准备进入 Day4。

### （新的一天从这里往下加）
