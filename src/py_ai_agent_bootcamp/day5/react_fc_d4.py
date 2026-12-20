# react_fc_d4.py
"""Day5-C/D：FC 版生产内核。
解析层 = 读结构化 tool_calls；超时熔断 / 连续失败 / 去重 全保留。
D-③ 收口：dead_tools 硬拦截 + 一条可刷新健康声明 + 仅在本步回执闭合后写。
D-④ 收口（可观测性）：把裸 print 换成「双轨日志」——
  · 控制台：一行人类可读，保留你在终端盯着看的能力；
  · 审计文件 audit.jsonl：一行一个 JSON，字段固定
    (ts/level/run/step/event/call_id/tool/tool_args/status/latency_ms/failure_count/dead_tools/msg)，
    超时·硬拦截·参数非法·未知工具·空帧 = WARN，熔断触发点 = ERROR，正常推进 = INFO。
  这是后面接真实支付接口做审计的底子：机器可解析、可按 level 告警、可按 latency 排查。
"""
import json
import os
import time
import logging

from py_ai_agent_bootcamp.day5.react import (
    llm_client, LLM_MODEL, MAX_STEPS, ALLOWED_TOOLS, run_tool_with_timeout,
)

MAX_TOOL_RETRIES = 3   # 同一工具连续失败几次后熔断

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
        if ev.get("tool"):           bits.append("tool=%s" % ev["tool"])
        if ev.get("status"):         bits.append("status=%s" % ev["status"])
        if ev.get("latency_ms") is not None: bits.append("%sms" % ev["latency_ms"])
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


def parse_one_tool_call(tc) -> dict:
    # 整帧级 final 不在此判（由调用方 if not msg.tool_calls 处理）；这里只处理单条调用
    name = tc.function.name
    if name not in ALLOWED_TOOLS:
        return {'type': 'action', 'tool': name, 'args': None, 'unknown_tool': True}
    try:
        args = json.loads(tc.function.arguments or '{}')
    except json.JSONDecodeError:
        reason = '工具 ' + name + ' 的 arguments 不是合法 JSON: ' + repr(tc.function.arguments)
        return {'type': 'invalid', 'tool': name, 'reason': reason}
    if name == 'add' and not ('a' in args and 'b' in args):
        return {'type': 'invalid', 'tool': name, 'reason': 'add 缺少必填参数: ' + repr(args)}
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
        llm_ms = round((time.monotonic() - t_llm) * 1000)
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

            # 参数无效
            if d['type'] == 'invalid':
                reason = d['reason']
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': '参数无效: ' + reason})
                fc = None
                broke = False
                if tool:
                    fc = failure_count[tool] = failure_count.get(tool, 0) + 1
                    if fc >= MAX_TOOL_RETRIES:
                        dead_tools.add(tool)
                        failure_count[tool] = 0
                        broke = True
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

            # 执行 + 超时封装（D-④：包一层 monotonic 计时，成功/失败都落一条结构化记录）
            t_tool = time.monotonic()
            try:
                result = run_tool_with_timeout(tool, d_args)
                tool_ms = round((time.monotonic() - t_tool) * 1000)
                # 兜底：万一底层是「返回超时字符串」而非抛异常，这里也能识别
                if isinstance(result, str) and ('执行超时' in result or '>3s' in result):
                    fc = failure_count[tool] = failure_count.get(tool, 0) + 1
                    broke = False
                    if fc >= MAX_TOOL_RETRIES:
                        dead_tools.add(tool); failure_count[tool] = 0; broke = True
                    messages.append({'role': 'tool', 'tool_call_id': cid, 'content': str(result)})
                    log('tool_timeout', logging.WARNING, step=step, call_id=cid[:8], tool=tool,
                        tool_args=d_args, status='timeout', latency_ms=tool_ms,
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
                tool_ms = round((time.monotonic() - t_tool) * 1000)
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
                log('tool_timeout' if is_timeout else 'tool_error', logging.WARNING,
                    step=step, call_id=cid[:8], tool=tool, tool_args=d_args,
                    status=('timeout' if is_timeout else 'error'), latency_ms=tool_ms,
                    failure_count=fc, dead_tools=sorted(dead_tools), msg=estr)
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


if __name__ == '__main__':
    # D-④ 验收：跑一次，看 audit.jsonl 每行是否合法 JSON、字段齐全、超时/熔断分级正确
    # 想看 timeout WARN + circuit_break ERROR，先把 react.py 里 add 的临时 time.sleep(10) 打开
    run_agent_fc(
        '你的任务是计算 100 + 200。必须调用 add 工具完成，不要用 echo。',
        'D-④-结构化可观测性'
    )
