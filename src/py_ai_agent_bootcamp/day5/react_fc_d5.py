# react_fc.py  (D-⑤ 交付版)
"""Day5-C/D：FC 版生产内核。
解析层 = 读结构化 tool_calls；超时熔断 / 连续失败 / 去重 全保留。
D-③ 收口：dead_tools 硬拦截 + 一条可刷新健康声明 + 仅在本步回执闭合后写。
D-④ 收口（可观测性）：把裸 print 换成「双轨日志」——
  · 控制台：一行人类可读，保留你在终端盯着看的能力；
  · 审计文件 audit.jsonl：一行一个 JSON，字段固定，超时·硬拦截·参数非法·未知工具·空帧 = WARN，
    熔断触发点 = ERROR，正常推进 = INFO。
D-⑤ 收口（参数类型二次校验 + 计时口径修复）：
  1) schema 写 "type":"number" 只是让模型「倾向于」给对，不构成保证；JSON 语法合法 != 类型正确。
     在 parse_one_tool_call 现有 invalid 之后，加一道基于 TOOLS_SCHEMA 的通用「类型关」，命中归入
     既有 role=tool 回执链（不破 D-① 协议）。显式排除 bool（isinstance(True,int) 为 True 的陷阱）、
     拒绝字符串数字、不做 int(v) 静默纠偏——宁可退回让模型重试，也不让「模型给了错类型」在审计里消失。
     日志侧把类型错误单列 status=type_mismatch / event=tool_type_mismatch，与 JSON 语法错误 invalid 分开统计。
  2) latency 口径修复：latency_ms 改「保留两位小数的浮点」（原 int() 向下取整会把亚毫秒压成 0）；
     超时额外拆出 wait_ms(引擎放弃等待点，恒等于 TOOL_TIMEOUT_S*1000) 与 pool_drain_ms(僵尸线程收尾时间)，
     不再用一个把 executor 关闭也算进去的墙钟值冒充「工具耗时」。
"""
import json
import os
import time
import logging

from py_ai_agent_bootcamp.day5.react import (
    llm_client, LLM_MODEL, MAX_STEPS, ALLOWED_TOOLS, run_tool_with_timeout,
)

MAX_TOOL_RETRIES = 3   # 同一工具连续失败几次后熔断
TOOL_TIMEOUT_S = 3.0   # 必须与 react.py 里 run_tool_with_timeout 的超时阈值一致；D-⑤ 用它换算 wait_ms

# ---------------- D-④ 可观测性日志层 ----------------
_AUDIT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit.jsonl")
_LOG = logging.getLogger("react_fc")


class _JsonFmt(logging.Formatter):
    """一行一条 JSON，专供审计/日志系统采集（ELK / Loki / SLS 都能直接吃）。"""
    def format(self, record):
        ev = getattr(record, "ev", {})
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(record.created))
                  + ".%03d" % record.msecs,
            "level": record.levelname,
        }
        payload.update(ev)
        return json.dumps(payload, ensure_ascii=False)


class _ConsoleFmt(logging.Formatter):
    """人类可读的一行，给终端调试用。"""
    def format(self, record):
        ev = getattr(record, "ev", {})
        bits = [record.levelname[0], "[%s步]" % ev.get("step", "-"), ev.get("event", "")]
        if ev.get("tool"):               bits.append("tool=%s" % ev["tool"])
        if ev.get("status"):             bits.append("status=%s" % ev["status"])
        if ev.get("latency_ms") is not None: bits.append("%sms" % ev["latency_ms"])
        if ev.get("wait_ms") is not None:      bits.append("wait=%sms" % ev["wait_ms"])
        if ev.get("pool_drain_ms") is not None: bits.append("drain=%sms" % ev["pool_drain_ms"])
        if ev.get("failure_count") is not None: bits.append("fc=%s" % ev["failure_count"])
        if ev.get("msg"):            bits.append("- " + str(ev["msg"]))
        return " ".join(str(b) for b in bits)


def _setup_logging():
    if _LOG.handlers:        # 幂等：重复调用不叠加 handler
        return
    _LOG.setLevel(logging.DEBUG)
    _LOG.propagate = False
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(_ConsoleFmt())
    _LOG.addHandler(ch)
    fh = logging.FileHandler(_AUDIT_PATH, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(_JsonFmt())
    _LOG.addHandler(fh)


_setup_logging()
# ---------------- 日志层结束 ----------------

TOOLS_SCHEMA = [
    {'type': 'function', 'function': {
        'name': 'add', 'description': '两个数字相加',
        'parameters': {'type': 'object',
                       'properties': {'a': {'type': 'number'}, 'b': {'type': 'number'}},
                       'required': ['a', 'b']}}},
    {'type': 'function', 'function': {
        'name': 'echo', 'description': '原样返回文本',
        'parameters': {'type': 'object',
                       'properties': {'text': {'type': 'string'}},
                       'required': ['text']}}},
]

# ---------------- D-⑤ 基于 schema 的通用参数类型二次校验 ----------------
# 直接从 TOOLS_SCHEMA 抽出每个工具的 properties / required，校验规则与声明同源，
# 以后新增工具只要在 schema 里写清楚 type，这里自动生效，无需再写 if name=='add' 特判。
_TOOL_PARAMS = {}
for _t in TOOLS_SCHEMA:
    _fn = _t['function']
    _TOOL_PARAMS[_fn['name']] = (
        _fn['parameters'].get('properties', {}),
        _fn['parameters'].get('required', []),
    )


def _type_name(v):
    if isinstance(v, bool):   return 'bool'    # 必须先判 bool：Python 里 isinstance(True, int) 为真
    if isinstance(v, int):    return 'int'
    if isinstance(v, float):  return 'float'
    return type(v).__name__


def _type_hint(st):
    return {'number':  '数字（如 100）而非字符串',
            'integer': '整数',
            'string':  '字符串',
            'boolean': '布尔值 true/false',
            'object':  'JSON 对象',
            'array':   'JSON 数组'}.get(st, st + ' 类型')


def _fits(v, st):
    """值 v 是否满足 schema 声明类型 st。number/integer 一律排除 bool。"""
    if isinstance(v, bool):  return st == 'boolean'
    if st == 'number':       return isinstance(v, (int, float))
    if st == 'integer':      return isinstance(v, int)
    if st == 'string':       return isinstance(v, str)
    if st == 'object':       return isinstance(v, dict)
    if st == 'array':        return isinstance(v, list)
    if st == 'boolean':      return isinstance(v, bool)
    return True   # 未知/省略 type 字段：宽松放行，不误伤


def _validate_args(name, args):
    """返回 (kind, reason)：kind in {None, 'invalid', 'type_mismatch'}。
    - 结构问题（非对象 / 缺必填）→ 'invalid'（与 JSON 语法错误同类，走 invalid 通道）
    - 类型不匹配（含字符串数字、bool 冒充 int、null）→ 'type_mismatch'
    静默纠偏被明确禁止：绝不 int('100') 自动转换，宁可退回让模型改。"""
    props, req = _TOOL_PARAMS.get(name, ({}, []))
    if not isinstance(args, dict):
        return 'invalid', ('工具 %s 的 arguments 应为 JSON 对象，实际收到 %s' % (name, _type_name(args)))
    for k in req:
        if k not in args:
            return 'invalid', ('缺少必填参数 %r；期望字段: %s' % (k, sorted(props)))
    for k, v in args.items():
        spec = props.get(k)
        if not spec:
            continue   # schema 未声明的额外字段：宽松放行
        st = spec.get('type')
        if st and not _fits(v, st):
            return 'type_mismatch', ('参数 %r 期望 %s，实际收到 %s(%r)。请传入%s后重新调用。'
                                     % (k, st, _type_name(v), v, _type_hint(st)))
    return None, None


def parse_one_tool_call(tc) -> dict:
    # 整帧级 final 不在此判（由调用方 if not msg.tool_calls 处理）；这里只处理单条调用
    name = tc.function.name
    if name not in ALLOWED_TOOLS:
        return {'type': 'action', 'tool': name, 'args': None, 'unknown_tool': True}
    try:
        args = json.loads(tc.function.arguments or '{}')
    except json.JSONDecodeError:
        reason = '工具 ' + name + ' 的 arguments 不是合法 JSON: ' + repr(tc.function.arguments)
        return {'type': 'invalid', 'tool': name, 'kind': 'invalid', 'reason': reason}
    # D-⑤：JSON 语法过了，再过一道类型关（必填存在性 + 严格类型），命中即归入 invalid 通道
    bad_kind, reason = _validate_args(name, args)
    if bad_kind:
        return {'type': 'invalid', 'tool': name, 'kind': bad_kind, 'reason': reason}
    return {'type': 'action', 'tool': name, 'args': args}


def run_agent_fc(task: str, label: str = '') -> str:
    bar = '=' * 60
    print('\n' + bar + '\n【' + label + '】\n任务: ' + task + '\n' + bar)

    # 结构化事件入口：把业务字段打包塞进 extra 的单个 key 'ev'，
    # 规避 LogRecord 保留属性名冲突（args/message/msg 等是 logging 内部字段）。
    def log(event, level=logging.INFO, **fields):
        fields['event'] = event
        fields['run'] = label
        _LOG.log(level, event, extra={'ev': fields})

    messages = [
        {'role': 'system', 'content': '你是严谨的助手，需要计算时调用工具，不要自行编造结果。'},
        {'role': 'user', 'content': task},
    ]
    failure_count = {}   # 连续失败计数
    last_key = None      # 去重指纹（仅成功后更新）
    dead_tools = set()   # D-③：已熔断工具，本任务内硬拦截
    state = {'health_idx': None}   # D-③：那条可刷新健康声明的下标

    def _refresh_health():
        if not dead_tools:
            return
        notice = ('【工具健康状态】以下工具已熔断、当前禁止调用：'
                  + '、'.join(sorted(dead_tools))
                  + '。请改用其他可用工具或直接作答，不要再尝试调用它们。')
        hi = state['health_idx']
        if hi is None:
            messages.append({'role': 'user', 'content': notice})
            state['health_idx'] = len(messages) - 1
        elif messages[hi]['content'] != notice:
            messages[hi]['content'] = notice   # 原地刷新

    def _diag():
        n_health = sum(1 for m in messages
                       if isinstance(m, dict) and m.get('role') == 'user'
                       and '工具健康状态' in (m.get('content') or ''))
        log('run_diag', logging.INFO, step='-', health_frames=n_health,
            total_messages=len(messages),
            msg='工具健康声明帧数=%s（D-③ 目标<=1）; messages总长=%s' % (n_health, len(messages)))

    for step in range(1, MAX_STEPS + 1):
        t_llm = time.monotonic()
        resp = llm_client.chat.completions.create(
            model=LLM_MODEL, temperature=0,
            messages=messages, tools=TOOLS_SCHEMA, tool_choice='auto',
        )
        llm_ms = round((time.monotonic() - t_llm) * 1000, 2)   # D-⑤：浮点，亚毫秒不再塌成 0
        msg = resp.choices[0].message
        messages.append(msg)   # assistant 整帧入栈
        n_calls = len(msg.tool_calls or [])
        log('model_call', logging.INFO, step=step, latency_ms=llm_ms,
            n_tool_calls=n_calls, msg='模型响应耗时')

        # 分支1：无 tool_calls -> 看 content（final / 空帧）
        if not msg.tool_calls:
            side = (msg.content or '').strip()
            if not side:
                messages.append({'role': 'user',
                                 'content': '模型既未调用工具也未输出任何文本（空帧）。请纠正后重试或直接作答。'})
                log('model_empty_frame', logging.WARNING, step=step, status='empty',
                    msg='模型既未调用工具也未输出文本')
                continue
            log('assistant_final', logging.INFO, step=step, status='final', msg=side)
            _diag()
            return side

        # 分支2：有 tool_calls -> 逐条处理、逐条回喂
        side = (msg.content or '').strip()
        if side:
            log('assistant_side_text', logging.INFO, step=step, msg='模型顺带说明: ' + side)
        log('frame_dispatch', logging.INFO, step=step, n_tool_calls=n_calls,
            msg='收到 %d 个并行 tool_calls' % n_calls)
        step_results = []

        for tc in msg.tool_calls:
            cid = tc.id
            d = parse_one_tool_call(tc)
            tool = d.get('tool')
            log('tool_call_decision', logging.INFO, step=step, call_id=cid[:8],
                tool=tool, tool_args=d.get('args'))

            # D-③ 前置硬拦截：已熔断工具不再真执行，但必须回喂配对的 role=tool
            if tool in dead_tools:
                blocked = '工具 ' + str(tool) + ' 已熔断、当前不可用，本步拒绝执行。请换工具或直接作答。'
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': blocked})
                log('tool_blocked', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                    status='blocked', dead_tools=sorted(dead_tools),
                    msg='熔断硬拦截，未消耗真实调用')
                step_results.append(blocked)
                continue

            # 未知工具：回喂即可（不在 schema，不并入 dead_tools）
            if d.get('unknown_tool'):
                err = '工具 ' + str(tool) + ' 不存在，可用: ' + str(sorted(ALLOWED_TOOLS))
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': err})
                log('tool_unknown', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                    status='unknown', msg=err)
                step_results.append(err)
                continue

            # 参数无效（D-⑤ 细分为 invalid / type_mismatch，回执链与熔断计数完全复用旧通道）
            if d['type'] == 'invalid':
                reason = d['reason']
                kind = d.get('kind', 'invalid')
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': '参数无效: ' + reason})
                fc = None
                broke = False
                if tool:
                    fc = failure_count[tool] = failure_count.get(tool, 0) + 1
                    if fc >= MAX_TOOL_RETRIES:
                        dead_tools.add(tool)
                        failure_count[tool] = 0
                        broke = True
                # 类型错误单独成类，便于分别统计「语法出错率」与「类型出错率」
                if kind == 'type_mismatch':
                    log('tool_type_mismatch', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                        tool_args=(tc.function.arguments), status='type_mismatch',
                        failure_count=fc, msg=reason)
                else:
                    log('tool_invalid', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                        status='invalid', failure_count=fc, msg=reason)
                if broke:
                    log('tool_circuit_break', logging.ERROR, step=step, tool=tool,
                        dead_tools=sorted(dead_tools),
                        msg='%s 连续失败达阈值，已熔断拉黑' % tool)
                step_results.append(reason)
                continue

            # 去重（仅成功后更新 last_key）
            d_args = d.get('args') or {}
            cur_key = str(tool) + ':' + str(sorted(d_args.items()))
            if cur_key == last_key:
                messages.append({'role': 'tool', 'tool_call_id': cid,
                                 'content': '你已用相同工具+参数执行过，请换思路或直接作答。'})
                log('tool_dedup', logging.INFO, step=step, call_id=cid[:8], tool=tool,
                    status='dedup', msg='重复调用被拦截（同工具+同参数且上次已成功）')
                step_results.append('重复调用被拦截')
                continue

            # 执行 + 超时封装（D-④：包一层 monotonic 计时；D-⑤：浮点 + 超时拆 wait/drain）
            t_tool = time.monotonic()
            try:
                result = run_tool_with_timeout(tool, d_args)
                tool_ms = round((time.monotonic() - t_tool) * 1000, 2)
                # 兜底：万一底层是「返回超时字符串」而非抛异常，这里也能识别
                if isinstance(result, str) and ('执行超时' in result or '>3s' in result):
                    fc = failure_count[tool] = failure_count.get(tool, 0) + 1
                    broke = False
                    if fc >= MAX_TOOL_RETRIES:
                        dead_tools.add(tool); failure_count[tool] = 0; broke = True
                    messages.append({'role': 'tool', 'tool_call_id': cid, 'content': str(result)})
                    _wait_ms = round(TOOL_TIMEOUT_S * 1000, 2)
                    log('tool_timeout', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                        tool_args=d_args, status='timeout', latency_ms=tool_ms,
                        wait_ms=_wait_ms, pool_drain_ms=round(max(0.0, tool_ms - _wait_ms), 2),
                        failure_count=fc, dead_tools=sorted(dead_tools), msg=str(result))
                    if broke:
                        log('tool_circuit_break', logging.ERROR, step=step, tool=tool,
                            dead_tools=sorted(dead_tools),
                            msg='%s 连续失败达阈值，已熔断拉黑' % tool)
                    step_results.append(result)
                    continue
                failure_count[tool] = 0
                last_key = cur_key
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': str(result)})
                log('tool_result', logging.INFO, step=step, call_id=cid[:8], tool=tool,
                    tool_args=d_args, status='success', latency_ms=tool_ms,
                    msg='Observation: ' + str(result))
                step_results.append(result)
            except Exception as e:
                tool_ms = round((time.monotonic() - t_tool) * 1000, 2)
                etype = type(e).__name__
                estr = str(e)
                is_timeout = ('超时' in estr) or ('>3s' in estr) or (etype == 'TimeoutError')
                err_msg = ('工具 %s 执行超时（>3s），强制中断。args=%s' % (tool, d_args)) if is_timeout \
                          else ('工具执行出错: %s: %s' % (etype, estr))
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': err_msg})
                fc = failure_count[tool] = failure_count.get(tool, 0) + 1
                broke = False
                if fc >= MAX_TOOL_RETRIES:
                    dead_tools.add(tool); failure_count[tool] = 0; broke = True
                extra = {}
                if is_timeout:
                    # D-⑤：放弃等待点 = 阈值(≈3000ms)，僵尸线程收尾 = 墙钟总耗时 - 阈值
                    _wait_ms = round(TOOL_TIMEOUT_S * 1000, 2)
                    extra['wait_ms'] = _wait_ms
                    extra['pool_drain_ms'] = round(max(0.0, tool_ms - _wait_ms), 2)
                log('tool_timeout' if is_timeout else 'tool_error', logging.WARNING,
                    step=step, call_id=cid[:8], tool=tool, tool_args=d_args,
                    status=('timeout' if is_timeout else 'error'), latency_ms=tool_ms,
                    failure_count=fc, dead_tools=sorted(dead_tools), msg=estr, **extra)
                if broke:
                    log('tool_circuit_break', logging.ERROR, step=step, tool=tool,
                        dead_tools=sorted(dead_tools),
                        msg='%s 连续失败达阈值，已熔断拉黑' % tool)
                step_results.append(err_msg)

        # D-③：本步所有 tool 回执已闭合，此处写入/刷新健康声明 100% 安全
        _refresh_health()

    log('run_exhausted', logging.WARNING, step='MAX',
        msg='MAX_STEPS(%s) 熔断触发' % MAX_STEPS)
    _diag()
    print('\n[审计] 结构化日志已写入: ' + _AUDIT_PATH)
    return '任务未在最大步数内完成。'


# ---------------- D-⑤ 纯逻辑自测（不依赖模型/网络，直接跑即可看到类型关生效） ----------------
def _selftest():
    class _Fn: pass
    class _TC: pass
    def _mk(name, arguments):
        tc = _TC(); f = _Fn(); f.name = name; f.arguments = arguments; tc.function = f; return tc
    cases = [
        ('add',  '{"a":100,"b":200}',   'action',  None),
        ('add',  '{"a":"100","b":200}', 'invalid', 'type_mismatch'),
        ('add',  '{"a":true,"b":200}',  'invalid', 'type_mismatch'),
        ('add',  '{"a":null,"b":200}',  'invalid', 'type_mismatch'),
        ('add',  '{"a":100}',           'invalid', 'invalid'),
        ('echo', '{"text":5}',          'invalid', 'type_mismatch'),
        ('sub',  '{"a":1}',             'action',  'unknown'),
    ]
    print('=' * 60)
    print('【D-⑤ 类型校验自测 · 离线，不联网】')
    print('=' * 60)
    allok = True
    for tn, aj, wt, wk in cases:
        r = parse_one_tool_call(_mk(tn, aj))
        if wk == 'unknown':
            ok = (r['type'] == wt) and r.get('unknown_tool')
        elif r['type'] == 'action':
            ok = (wt == 'action') and wk is None
        else:
            ok = (r['type'] == wt) and r.get('kind') == wk
        allok = allok and ok
        got = r.get('kind') or ('unknown' if r.get('unknown_tool') else 'action')
        print('  [%s] %-20s args=%-22s 期望=%-8s 实际=%-8s reason=%s'
              % ('PASS' if ok else 'FAIL', tn, aj, wk or wt, got, r.get('reason')))
    print('自测结论: ' + ('全部通过' if allok else '存在未通过项'))
    return allok


if __name__ == '__main__':
    _selftest()
    # D-⑤ 联网验收：模型若肯正常给数字，tool_result 正常、无 type_mismatch。
    # 想主动逼出 type_mismatch，可临时在 create 之后伪造一条字符串参数的 tool_call，
    # 或把系统提示改成「故意用字符串传参」观察回喂自纠（详见对话）。
    run_agent_fc(
        '你的任务是计算 100 + 200。必须调用 add 工具完成，不要用 echo。',
        'D-⑤-参数类型二次校验'
    )
