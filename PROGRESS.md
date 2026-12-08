# 学习进度日志（PROGRESS.md）

> 定位：**情景记忆**。记录「哪天干了啥、学到哪、卡在哪、commit 了啥」。
> 用法：**每次开场随 MENTOR_BOOT.md 一起作为附件上传**（本文件是唯一进度真相源，比启动卡更详细）。
> 每天学完在「每日流水」末尾**追加一条**，并更新「里程碑总览」「当前状态」两节。
> 它与 MENTOR_BOOT.md 的分工：启动卡=长期契约（很少改），本文件=天天变的进度台账。

---

## 一、里程碑总览（勾选式）

- [x] 本地开发环境搭建（uv 初始化 + 虚拟环境激活）
- [x] Git 仓库关联远程（origin → github.com:zongzc/py_ai_agent_bootcamp）
- [x] 双分支建立并推送（main / dev，均已 track origin）
- [x] .gitignore 配置（排除 .venv/ / __pycache__/ / *.pyc）
- [x] 第1周 Day2：Python 语法精准补课（针对 PHP/Java 背景）
- [x] 第1周 Day3：异步 async/await + httpx + 失败重试闭环
- [x] 第1周 Day4：Pydantic v2 结构化输出全链路（反序列化/嵌套/约束/序列化/失败重试抛异常）
- [ ] 第1周 Day5-7：徒手造 ReAct Agent 内核（5 个防御机制，<=200 行）——进行中
- [ ] 第1周收尾：Agent 内核单测全绿 + 整合版路线第1周验收

---

## 二、当前状态（每次开场我会读这里）

- **所处周次**：第 1 周
- **下一个未完成任务**：Day5 第一步 —— 裸 ReAct 循环（mock_llm 假大脑 + run_tool 假工具，先跑通「想->做->看->再想」脊椎，暂不调真 LLM、暂不加防御）
- **工作分支**：dev
- **仓库状态**：工作区干净，main/dev 均与远端同步

---

## 三、每日流水（向下追加，最新的写在最下面）

### 2026-11-22 ｜ 环境搭建收尾
- 完成：uv 项目脚手架、Git 双分支、首次 push 全部验证通过
- 卡点：无
- commit：c1be5c2（Initial commit: uv project scaffold）
- 备注：确认了「跨会话失忆」根因是 Token 窗口，搭建 memory/ + 启动卡体系

### 2026-11-23 ｜ Day2：Python 语法精准补课
- exercise_2_1.py：dataclass + field(default_factory=dict) 跑通；给 ToolCall 加 is_valid() 方法，返回类型注解 -> bool 已理解
- 装饰器（day2/deco_demo.py）：手写 log_time（外层接收 func、内层 wrapper 加前后日志）
- 解决 TypeError：wrapper 参数写死 -> 改成 *args, **kwargs 透传；跑通 hello("张三", age=20)
- 踩坑①：wrapper(*args, **keyword) 里 keyword 是普通参数名，接不住 age=20，必须 **kwargs 才能收集关键字参数
- 踩坑②：报错信息里的 log_time.<locals>.wrapper 说明错误发生在内层函数
- 待补（后续闭环）：wrapper 补 result = func(...) / return result；functools.wraps 保留 __name__；恢复被注释的装饰时机验证行
- （Day2 全部 5 个必补点在 PROGRESS 早期版本已闭环，见 boot card 历史快照：type hints / dataclass / 装饰器 retry+timing / 异常体系 parse_json+SchemaParseError+raise from / 模块化相对导入；全程纯标准库，无新增依赖）

### Day3 ｜ 异步 async/await + httpx + 失败重试（已闭环）
- 点① async/await 最小骨架：四步教学（sync->async->await->事件循环），理解协程调度本质
- 点② gather 并发请求：多任务并发 + 返回顺序与传入顺序一致的契约验证
  - 踩坑教训①：Future/Task 对象必须 await，否则协程不会真正执行
- 点③ httpx.AsyncClient：连接复用、异步上下文管理器
  - 踩坑教训②：资源生命周期——async with 退出即关闭 client，依赖它的协程必须在退出前 await 完
- 点④ 失败重试 + 超时兜底：fetch_with_retry 实现指数退避 + 抖动（base_delay×2^attempt + uniform(0, delay×0.3)）
  - ConnectTimeout 正确归入可重试（它是 TimeoutException 子类）
  - last_exc: Exception | None = None 防御性初始化；超时绑 client 不绑函数；max_retries=2 对应 3 次尝试
- 概念答疑：Exception | None（类型注解）vs = None（运行时赋值）两个 None 的区别；退避为何用 2^n（匹配服务端恢复曲线）、抖动为何取 delay×0.3（AWS/gRPC 推荐经验值）
- 依赖：httpx>=0.29.0（已 uv add，uv.lock 同步，uv pip list / uv pip freeze 均为 0.29.0）
- 收口：Day3 代码已 git commit & push dev 分支

### Day4 ｜ Pydantic v2 结构化输出全链路（已闭环，导师盖章通过）
> 一句话：把 LLM 吐出来的脏文本，用 Pydantic 洗成「要么是强类型对象、要么明明白白炸给你看」的安检管线——这条管线就是 Day5 ReAct 里「工具参数解析 + 自动纠错 + 熔断」的雏形。

- 点① BaseModel（weather_demo.py）：脏文本 -> 强类型对象
  - 认知：字符串数字 "25" 自动转 int（coerce 是特性不是 bug，要严格可加 Field(strict=True)）；可选字段必须显式 str | None = None
- 点② 嵌套模型（forecast_demo.py）：父模型套子模型 list（daily: list[DailyWeather]）
  - 认知：报错坐标能精确到 daily.0.date 这种嵌套路径，正是回喂 LLM 改错的地址
- 点③ Field 约束 + 自定义校验器（constraint_demo.py）：ge/le/min_length 硬格式关 + @field_validator 软业务关
  - 血泪坑（本域最重的一条）：validator 的触发区间不能被 Field 完全遮蔽，否则 validator 是死代码；每个出口必须 return v（忘了返回会变 None）
- 点④ Schema 导出（schema_demo.py）：model_json_schema()
  - 认知：带 default（含 default_factory）的字段不进 required；一份 Schema 同时演示「必填/非必填」
- 总验收（schemas.py）：四块焊成一条链 + 失败重试 max_attempts 次 -> 仍失败抛自定义异常（绝不 return None）+ from last_exc 异常链
  - ≥3 个 BaseModel：DailyWeather / CityForecast / ForecastResponse
  - daily 用 Field(default_factory=list)，current 无默认值 -> required=['city','temperature','current']

- 本轮 review 揪出的 4 个真实 bug（教训栏，面试可讲，务必别丢）：
  1. validator 死代码：temperature 触发区 80~120 整个落在旧 Field(le=60) 禁区外，被 Field 先拦，validator 从不执行 -> 放宽 Field(le=200) 让 validator 有活干，报错 type 才从 less_than_equal 变 value_error
  2. 用 assert 做参数校验：assert 在 python -O 下被跳过 -> 改 if + raise ValueError
  3. 改了 ParseFailedError.__init__ 加了 raw/attempts 必填参数，却没同步改 raise 调用点 -> TypeError；纪律：动了一个类的 __init__，先全局搜类名把每个调用点过一遍
  4. 异常链职责重叠：__init__ 里又写 self.__cause__ = cause，和 raise X from Y 重复 -> 异常链交给 from，__init__ 只放业务结论 + 结构化字段(raw/attempts)，且 raw/attempts 给默认值防漏传炸主流程

- 三道认知自测（导师判定通关）：
  1. print(e) 看不到「温度华氏」具体原因——细节在底层 ValidationError，from last_exc 只是把它钉在 e.__cause__ 这根引用线上；print(e) 只读正面 message，不自动顺藤摸瓜；能自动抖出整条链的是 traceback 打印机（程序崩溃时），不是 str(e)。from 是钉钉子，不是复制粘贴。
  2. return None 坏在「延迟爆炸 + 可被调用方忘记判断」：错误不在第一现场炸，憋到后面某步 NoneType 崩，追不回；且 if obj is None 忘写也照跑，雷埋进生产。raise 是强制中断、绕不过去。
  3. 单独定义 ParseFailedError 的灵魂 = 类型即标签：让上层 except ParseFailedError 精准接住「解析彻底失败」这一种，而 except Exception 会把真 bug（KeyError/TypeError…）一起吞掉、掩盖真问题。
- 收口：git add src/py_ai_agent_bootcamp/day4/ && git commit -m "Day4: Pydantic 结构化输出全链路闭环" && git push origin dev（已执行，待贴输出确认）

### （新的一天从这里往下加）
