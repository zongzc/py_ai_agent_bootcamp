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
- [x] 第1周 Day5-A：防御实战压力测试（4 类攻击用例全通关）
- [x] 第1周 Day5-B：自愈逻辑抽进 react.py 主循环（超时/重试/熔断/格式纠偏）
- [x] 第1周 Day5-C：Function Calling 替换正则 parse（react_fc.py，攻击1 对照实验通过）
- [x] 第1周 Day5-D：FC × 超时熔断合体 → 生产级最小 Agent 内核（D①~⑤ 五道防线全收口）
- [ ] 第1周 Day6-7：徒手造 ReAct Agent 内核收口（5 个防御机制，<=200 行）
- [ ] 第1周收尾：Agent 内核单测全绿 + 整合版路线第1周验收

---

## 二、当前状态（每次开场我会读这里）

- **所处周次**：第 1 周 ｜ Day5 已收口（C + D 全通），下一步 Day6-7 内核收口 + 第1周验收
- **本阶段已打通**：A 防御实战（4 攻击全通关）→ B 自愈进主循环 → C Function Calling 替换正则 parse → D①~⑤ 五道防线（并行 tool_calls / 混合帧 / 熔断膨胀治理 / 结构化审计日志 / 参数类型二次校验）全部收口
- **下一个未完成任务**：Day6-7 —— 内核收口（5 个防御机制齐备、<=200 行）+ 第1周整合版路线验收
- **再下一步**：第 2 周 企业级 RAG + 评测（Chunking/混合检索/Rerank/引用溯源）
- **工作分支**：dev
- **仓库状态**：react_fc_d5.py 为 Day5 最终版（含 D①~⑤ 全部改动，离线自测 7/7 PASS）；react.py / test_attack.py / react_fc*.py 待 commit + push dev
- **当前所用模型**：qwen3.8-27b（原生支持 Function Calling）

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

### Day5 ｜ 徒手造 ReAct Agent 内核：A 防御实战 + B 自愈进主循环（A/B 已闭环，导师盖章）
> 一句话：先用 4 个攻击用例把裸 ReAct 的 5 个病例逼出来（A），再把这些临时补丁从测试脚本正式抽进 react.py 主循环，让「出错→回喂→自愈」成为 Agent 的默认能力（B）。

#### A 阶段 ｜ 防御实战压力测试（4 类攻击全通关）
在 test_attack.py 里用临时补丁逐个验证 5 个防御点，逼出 5 个真实病例：
- 攻击1（白名单）：模型幻觉出 multiply 工具 + `add(30+6)` 脏格式 → 正则贪婪吞参数（病例①）
- 攻击2（死循环）：`用 echo 反复输出 loop 永不 finish` → MAX_STEPS 熔断生效（病例③）
- 攻击3（思考泥潭）：超长 Thought 反复推演不给结论（病例④）
- 攻击4（Timeout 实战）：`time.sleep(10)` + `STEP_TIMEOUT_SECONDS=3` 验证超时链路——
  - 实锤：TimeoutError 被抛出 → 被外层 except 捕获转 observation 喂回 → 主循环存活走完 4 步 → 程序没崩没卡死
  - 暴露病例⑤：超时后模型自行降级作弊——第4步绕过 add 直接心算 Final Answer: 300（生产环境若 add 是支付接口就是事故）
- 附带发现：模型会偷懒省略字段，第1步直接吐 Action 不写 Thought → parse 必须对缺失字段容错

#### B 阶段 ｜ 自愈逻辑抽进 react.py 主循环（通关）
把 A 的临时补丁正式写进主循环，三层防御 + 统一错误出口：
- 架构纠偏（本轮最大卡点）：上一轮伪代码假设了 `messages 列表 + call_llm()`，但我真实架构是 `observations 字符串一路累加 + llm_client.chat.completions.create 现拼`。纠正为——llm_client 收敛到 react.py 一份，test_attack.py 删掉自己的 client/run_agent/_feed_back，改成 `from ...react import run_agent`。client 不是丢了，是被收敛。
- parse_llm_output 重写为分级返回 dict：`action` / `final` / `invalid`（格式或参数非法不崩）/ `unknown_tool`（白名单前置，先分清「工具不存在」还是「参数错」）。`Action\s*[:：]\s*(\w+)` 的 `\w+` 在 `(` 处停住，`add(30+6)` 正确拆成 tool=add + args{a:30,b:6}——病例①根治
- run_tool / run_tool_with_timeout 改吃结构化 args（dict，不再吃字符串），与新 parse 对齐
- run_agent 三分支 + 双计数线：
  - `failure_count`（同一工具连续失败→熔断，治病例⑤超时硬重试）
  - `last_key`（相同工具+参数重复调用→打断，治病例④ echo 死循环）
  - 关键细节①：`last_key` 只在工具「执行成功」后才更新；失败也更新会让超时后的重试被误判成重复，永远凑不满 3 次熔断
  - 关键细节②：去重线治「执行成功但无意义」，熔断线治「执行失败的重试」，两条线分工不冲突
- 攻击4 带熔断重跑实锤：第1/2步超时累 count，第4步真实第3次超时触发熔断话术，第5步模型主动说出「add 已连续失败被熔断，不能再调用」→ 代码写的话术模型吃进去并服从了；最终答案从 A 的「心算 300 作弊」变成 B 的「诚实报告 add 不可用」——病例⑤正式治好
- 计数语义澄清：第3步那帧是「格式漂移帧」（invalid 且无 tool），走格式纠正分支不消耗 add 失败预算，所以熔断在第4步而非第3步——格式错是模型的锅，不记工具账，这是正确设计

#### 概念答疑 ｜ 「空 Thought」是否正常
- 现象：第3步 `Thought:` 后面空白。根因：那帧模型吐纯自然语言（连 Action/Final Answer 都没有），正则抠不到 → 返回空串 → 打印空白。源头就没有，不是解析器弄丢，是容错设计。
- 分两种空 Thought：① 良性偷懒（只省 Thought 但有 Action，正常执行，无害）；② 整帧漂移（本例，被 invalid 分支兜住→回喂纠偏→下一帧自愈）。主信号不在 Thought 空不空，而在紧跟的「格式/参数错误」诊断行。

#### C 阶段 ｜ Function Calling（进行中 · 已讲透，待动手）
> 认知升级：文本 ReAct 的所有格式类病例（①③④空Thought），根源是用「自然语言+正则」去模拟本该是结构化的东西。FC 把「模型表演格式 + 我正则拆包」整个环节删掉——框架强约束输出结构，格式漂移几乎消失。但 FC 只治格式漂移，不治语义错误（参数幻觉/类型错仍要留 B 阶段的 json.loads 回喂与校验）。
- 已确认 qwen3.8-27b 原生支持 Function Calling（也支持结构化输出/联网搜索/前缀续写）
- 待做三段骨架（新建 react_fc.py，保留 B 阶段 react.py 作对照）：① `TOOLS_SCHEMA`（add/echo 的 JSON Schema，name 是枚举）② create 加 `tools=TOOLS_SCHEMA, tool_choice="auto"` ③ 用 `msg.tool_calls` 替代正则 parse（读 `tc.function.name` / `json.loads(tc.function.arguments)`；无 tool_calls = 直接文本答案，等价旧 Final Answer）
- qwen3.8-27b 特有坑：默认开思考模式，思考走 `reasoning_content` 字段不是 `content`；但 `tool_calls` 不受影响
- C 的验证任务 = 对照实验：重跑攻击1，看 FC 下模型第一帧还会不会幻觉 multiply（理论上不会，工具名是 schema 枚举）
- 免费模型避坑：`qwen-plus-character` 这类特化版大概率不支持 FC，别拿它测 C 阶段

#### 插曲 ｜ 模型计费事故（止损记录）
- 起因：早期被推荐 `qwen-plus`，但我账号免费额度列表（128 个模型）里根本没有 qwen-plus 本体（只有 qwen-plus-character），每次调用直接按量付费、已实名 → 产生真实扣费。与「用完即停」开关无关——没额度可停，开关对无效模型不生效。
- 导师已认错并纠正：不是开关没开、也不是 qwen-plus 有 100 万额度（那是文档拿 qwen-max 的通用举例，不代表每个模型都有）
- 止损动作：删 API Key（最硬）→ 批量「一键开启所有模型用完即停」→ 查账单/必要时提工单
- 教训（写进流程纪律）：推荐模型前必须先让用户核对控制台免费额度列表，模型 Code 完全照抄页面字符串（带日期后缀与不带的是两个独立模型、各自独立额度）；名字越短越通用，后缀越多越特化（-character/-math/-code 要避开）

#### 收口
- A、B 两阶段代码已跑通并盖章；react.py / test_attack.py 待 commit
- 待办：动手 C（react_fc.py 骨架）→ 贴攻击1 FC 首帧输出 → 通后进 D

### 2026-12-20 ｜ Day5 C + D 收口：Function Calling × 超时熔断合体（D①~⑤ 五道防线全通）
> 一句话：把 C 阶段的 FC 骨架与 B 阶段的超时/熔断正式合体，再用 D①~⑤ 五个补丁把「协议违规 / 信息丢失 / 上下文膨胀 / 不可审计 / 类型失守」五个缺口逐个堵死，得到生产级最小 Agent 内核。

#### C 阶段 ｜ Function Calling 替换正则 parse（已闭环）
- react_fc.py 三段骨架：① `TOOLS_SCHEMA`（add/echo，工具名是 schema 枚举）② create 带 `tools=TOOLS_SCHEMA, tool_choice="auto"` ③ 用 `msg.tool_calls` 替代正则 parse（读 `tc.function.name` + `json.loads(tc.function.arguments)`；无 tool_calls = 直接文本答案）
- 对照实验（重跑攻击1）：FC 下模型第一帧不再幻觉 multiply —— 工具名被 schema 枚举锁死，格式类病例①③④ 根治
- 认知边界：FC 只治格式漂移，不治语义错误（参数幻觉/类型错仍要 json.loads 回喂 + 校验）；qwen3.8-27b 默认开思考模式，思考在 `reasoning_content` 字段，但 `tool_calls` 不受影响

#### D 阶段 ｜ FC × 超时熔断合体：五道防线
- **D-① 并行 tool_calls 支持（协议级 bug，不改就 400）**
  - 病根：旧代码 `tc = msg.tool_calls[0]`，第二个调用的 `tool_call_id` 永远没有配对的 `role=tool` 回执 → 下一轮请求直接 400。这是协议违规，不是优化项
  - 改法：`parse_fc_message` 拆成 `parse_one_tool_call(tc)`，外层 `for tc in msg.tool_calls` 逐条解析、逐条执行、逐条回喂；assistant 整帧只 `append` 一次（在 for 外面，放进里面会重复入栈 N 次）
  - 关键认知（`final` 去哪了）：`final` 没被删，是「搬家」——它是**整帧级**语义（这帧不调工具），粒度拆到「单条」后看不到整帧，只能上移到 `if not msg.tool_calls:` 分支；`invalid`/`action` 是条级的，留在解析函数里。`if not msg.tool_calls` 就是新的 final 判定
  - 去重 `last_key` 仍是全局单值（同帧两条相同参数，第二条被拦）；熔断计数按工具名聚合不按 call_id
  - 验收：一帧 2 个 add（3+4 / 5+6）→ 两个 call_id 都有 Observation（7、11），final 同时含 7 和 11，全程无 400
- **D-② 混合帧（content 与 tool_calls 同时非空）**
  - 性质：不是 400 违规，是「信息被吞」的可观测性缺口（整帧入栈已让 content 进历史，控制流也安全，只是日志里读不到）
  - 改法：`side_text = (msg.content or "").strip()` 统一归一（None/""/纯空白一个口径）；有 tool_calls 时**只 print、不 return、不 append**
  - 红线：严禁把 content 伪装成 `role=tool` 消息存 —— 它不是任何 tool_call_id 的回执，会造成 id 错配再触发 400；content 待在 assistant 帧里就够了
  - 验收：第1步同时出现「顺带说明」与「收到 1 个 tool_calls」，工具正常返回 7，content 未被误判成 final 提前退出
  - 顺手清死代码：旧 `parse_fc_message` 已无调用点，删除
- **D-③ 熔断膨胀治理**
  - 病A 膨胀：旧版每熔断一次就 append 一条「禁止再调用」user 帧，长任务堆出多条重复废话，token 涨且干扰模型
  - 病B 劝不住：旧版熔断后 `failure_count=0`，只是嘴上劝、没有拦截，模型再点 add 照样真跑一遍再卡 3 秒
  - 三件套：① `dead_tools` 黑名单 + `for tc` 开头前置硬拦截（命中直接回 `role=tool` 拒绝执行，不耗真实调用、不再等超时）② 一条**可刷新的工具健康声明** user 帧（幂等，原地改 content，历史里永远只有 1 条）③ 该声明只在 `for tc` 循环跑完、本步所有回执闭合后才写（协议安全，防 400）
  - 验收：`run_diag` 里 `health_frames=1`（旧版会随熔断次数上涨）；正常跑看不到 `[熔断硬拦截]` 是好事 —— 健康声明先劝住了模型，硬拦截是保险丝、没烧说明第一道防线接住了
  - 隔离验法：临时注释 `_refresh_health()` 只留硬拦截，模型收不到告知会继续点 add，日志连刷硬拦截且不再卡 3 秒
- **D-④ 结构化可观测性日志（审计底子）**
  - 双轨：控制台人类可读 + `audit.jsonl` 机器可读（每行一条完整 JSON，可被 ELK/Loki 直接采）
  - 字段：`ts/level/run/step/event/call_id/tool/tool_args/status/latency_ms/failure_count/dead_tools/msg`
  - `status` 八类：success / timeout / error / blocked / invalid / unknown / dedup / empty，外加 final
  - 坑①：`args` 是 `logging.LogRecord` 保留属性名，`extra={'args':...}` 直接 KeyError（实测坐实）→ 字段必须叫 `tool_args`
  - 坑②：`extra=` 是平铺到 record 上，容易撞内置属性（module/msg/name…）→ 统一打包进单个 key `'ev'`，两个 Formatter 都从 `record.ev` 取，一次规避整类冲突
  - 坑③：latency 必须 `time.monotonic()`，`time.time()` 会因 NTP 校时回拨算出负数耗时
  - 级别：tool_timeout / tool_error / tool_blocked / tool_invalid / tool_unknown / model_empty_frame = WARN；`tool_circuit_break` = 唯一 ERROR —— 熔断从「话术」升级成「可告警事件」
  - 验收：正常链路全 INFO 无副作用（D-③ 成果未被破坏，health_frames 仍 1）；故障链路恰好一条 ERROR + 三条 WARN，`failure_count` 1→2→3 与 `dead_tools=["add"]` 对得上
- **D-⑤ 参数类型二次校验（Day5 收官）**
  - 病根：schema 写 `"number"` 只让模型「倾向」给对，不构成保证；`{"a":"100"}` 语法合法、`json.loads` 通过、API 不拦（FC 只校验 JSON 语法，不校验你的 schema）；`add` 拿字符串去加，轻则 TypeError 被记成 error，重则悄悄算出错账还标 success —— 支付场景最怕的「看起来合法的错账」
  - 改法：`parse_one_tool_call` 里 JSON 语法关之后再补 `_validate_args`，**直接从 `TOOLS_SCHEMA` 读 properties/required**（校验规则与声明同源，加新工具不用改校验代码）
  - 拦四类：字符串数字 → `type_mismatch`；bool 冒充 int（**先显式判 bool**，避 `isinstance(True,int)==True` 陷阱）→ `type_mismatch`；null → `type_mismatch`；缺必填 → `invalid`；JSON 语法坏 → `invalid`
  - 三原则：走既有 invalid 回执链（不破 D-① 协议，照样计 `failure_count`、照样能熔断）；**绝不静默纠偏**（不做 `int("100")` 自动转换，宁可退回让模型重试，否则「模型给了错类型」这件事在审计日志里消失）；分开统计（新增 `event=tool_type_mismatch / status=type_mismatch`，生产上「语法出错率」和「类型出错率」是两个优化方向）
  - 回喂文案要可操作：「参数 'a' 期望 number，实际收到 str('100')。请传入数字（如 100）而非字符串后重新调用。」
  - 验收：离线自测 `_selftest()` 7/7 PASS（字符串 / bool / null / 缺字段 / echo 传数字 / 未知工具 sub）

#### 附带修复 ｜ latency 口径（用户点名）
- 旧问题一：`latency_ms` 用 `int()` 向下取整，亚毫秒的 add 一律塌成 0ms → 改两位小数浮点（0ms → 0.42ms）
- 旧问题二：超时的 10000ms 混进了 executor 关闭时等僵尸线程的时间，冒充「工具耗时」→ 拆两字段 `wait_ms`（引擎放弃等待点，恒 = `TOOL_TIMEOUT_S×1000` = 3000.0）+ `pool_drain_ms`（僵尸线程实际拖的剩余 = 实测总耗时 − 3000）
- 查证结论：`future.result(timeout=)` 只是「我不等了」不是「任务停了」；Python 无法从外部杀线程；`ThreadPoolExecutor` 关闭时会等已提交任务跑完 → 所以 sleep(10) 时读出 10000ms（3000 wait + 7000 drain）
- 常量 `TOOL_TIMEOUT_S = 3.0` 必须与 `react.py` 的 `run_tool_with_timeout` 阈值保持一致（代码注释已写死提醒）

#### 收口
- `react_fc_d5.py` 为 Day5 最终版（①②③④⑤ 全累积），离线自测全过；待 commit + push dev
- 下一步：Day6-7 —— 内核收口（5 个防御机制齐备、<=200 行）+ 第1周整合版路线验收

### （新的一天从这里往下加）
