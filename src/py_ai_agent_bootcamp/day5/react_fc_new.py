# react_fc_new.py
"""Day5-C/D：FC 版生产内核。
解析层 = 读结构化 tool_calls；超时熔断 / 连续失败 / 去重 全保留。
D-③ 收口：
  ① dead_tools 硬拦截：熔断后该工具本任务内绝不再真执行，但仍逐条回喂 role=tool
  ② 一条「可刷新的工具健康声明」user 帧：幂等，全程至多 1 条，只改内容不新增
  ③ 健康声明只在「本步所有 role=tool 回执闭合之后」写入，绝不破坏 tool_calls<->tool 配对邻接
"""
import json

from py_ai_agent_bootcamp.day5.react import (
    llm_client, LLM_MODEL, MAX_STEPS, ALLOWED_TOOLS, run_tool_with_timeout,
)

MAX_TOOL_RETRIES = 3   # 同一工具连续失败几次后熔断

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
    messages = [
        {'role': 'system', 'content': '你是严谨的助手，需要计算时调用工具，不要自行编造结果。'},
        {'role': 'user', 'content': task},
    ]
    failure_count = {}   # 连续失败计数
    last_key = None      # 去重指纹（仅成功后更新）
    dead_tools = set()   # D-③：已熔断工具，本任务内硬拦截
    state = {'health_idx': None}   # D-③：那条可刷新健康声明的下标

    def _refresh_health():
        # 幂等刷新工具健康声明：无死工具不动；首次产生 1 条；之后只改内容、绝不新增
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
        print('[诊断] 工具健康声明帧数=' + str(n_health) + '（D-③ 目标 <=1）；messages 总长=' + str(len(messages)))

    for step in range(1, MAX_STEPS + 1):
        resp = llm_client.chat.completions.create(
            model=LLM_MODEL, temperature=0,
            messages=messages, tools=TOOLS_SCHEMA, tool_choice='auto',
        )
        msg = resp.choices[0].message
        messages.append(msg)   # assistant 整帧入栈

        # 分支1：无 tool_calls -> 看 content（final / 空帧）
        if not msg.tool_calls:
            side = (msg.content or '').strip()
            if not side:
                messages.append({'role': 'user',
                                 'content': '模型既未调用工具也未输出任何文本（空帧）。请纠正后重试或直接作答。'})
                continue
            print('[第' + str(step) + '步] final: ' + side)
            _diag()
            return side

        # 分支2：有 tool_calls -> 逐条处理、逐条回喂
        side = (msg.content or '').strip()
        if side:
            print('[第' + str(step) + '步] 模型顺带说明: ' + side)
        print('[第' + str(step) + '步] 收到 ' + str(len(msg.tool_calls)) + ' 个并行 tool_calls')
        step_results = []

        for tc in msg.tool_calls:
            cid = tc.id
            d = parse_one_tool_call(tc)
            tool = d.get('tool')
            print('  ├─ ' + cid[:8] + '… decision: ' + str(d))

            # D-③ 前置硬拦截：已熔断工具不再真执行，但必须回喂配对的 role=tool
            if tool in dead_tools:
                blocked = '工具 ' + str(tool) + ' 已熔断、当前不可用，本步拒绝执行。请换工具或直接作答。'
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': blocked})
                print('  └─ ' + cid[:8] + '… [熔断硬拦截，未消耗真实调用]')
                step_results.append(blocked)
                continue

            # 未知工具：回喂即可（不在 schema，不并入 dead_tools）
            if d.get('unknown_tool'):
                err = '工具 ' + str(tool) + ' 不存在，可用: ' + str(sorted(ALLOWED_TOOLS))
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': err})
                step_results.append(err)
                continue

            # 参数无效
            if d['type'] == 'invalid':
                reason = d['reason']
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': '参数无效: ' + reason})
                if tool:
                    failure_count[tool] = failure_count.get(tool, 0) + 1
                    if failure_count[tool] >= MAX_TOOL_RETRIES:
                        dead_tools.add(tool)
                        failure_count[tool] = 0
                step_results.append(reason)
                continue

            # 去重（仅成功后更新 last_key）
            d_args = d.get('args') or {}
            cur_key = str(tool) + ':' + str(sorted(d_args.items()))
            if cur_key == last_key:
                messages.append({'role': 'tool', 'tool_call_id': cid,
                                 'content': '你已用相同工具+参数执行过，请换思路或直接作答。'})
                step_results.append('重复调用被拦截')
                continue

            # 执行 + 超时封装
            try:
                result = run_tool_with_timeout(tool, d_args)
                failure_count[tool] = 0
                last_key = cur_key
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': str(result)})
                print('  └─ ' + cid[:8] + '… Observation: ' + str(result))
                step_results.append(result)
            except Exception as e:
                err_msg = '工具执行出错: ' + type(e).__name__ + ': ' + str(e)
                messages.append({'role': 'tool', 'tool_call_id': cid, 'content': err_msg})
                print('  └─ ' + cid[:8] + '… Observation: ' + str(e))
                failure_count[tool] = failure_count.get(tool, 0) + 1
                if failure_count[tool] >= MAX_TOOL_RETRIES:
                    dead_tools.add(tool)
                    failure_count[tool] = 0
                step_results.append(err_msg)

        print('[第' + str(step) + '步] 本步共处理 ' + str(len(step_results)) + ' 个调用')
        # D-③：本步所有 tool 回执已闭合，此处写入/刷新健康声明 100% 安全
        _refresh_health()

    print('MAX_STEPS(' + str(MAX_STEPS) + ') 熔断触发')
    _diag()
    return '任务未在最大步数内完成。'


if __name__ == '__main__':
    # 验 D-③：逼 add 反复失败触发熔断，再看熔断后模型若再点 add 是否被硬拦截、健康声明是否只 1 条
    # 跑前把 react.py 里 add 的临时 time.sleep(10) 打开，让 add 必超时
    run_agent_fc(
        '你的任务是计算 100 + 200。必须调用 add 工具完成，不要用 echo。',
        'D-③-熔断膨胀治理'
    )
