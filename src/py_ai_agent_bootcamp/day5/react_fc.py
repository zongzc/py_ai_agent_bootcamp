# react_fc.py
"""Day5-C：FC 版生产内核。
把「正则 parse 模型文本」整层换成「读结构化 tool_calls」，
超时熔断 / 连续失败计数 / 重复打断 原样保留。
"""
import json

# 复用 B 阶段已有资产（client、run_tool、超时封装、常量都在 react.py）
from py_ai_agent_bootcamp.day5.react import (
    llm_client, LLM_MODEL, MAX_STEPS, ALLOWED_TOOLS, run_tool_with_timeout,
)

MAX_TOOL_RETRIES = 3   # 同一工具连续失败几次后熔断

# 1. 工具菜单（结构化 schema 注册，替代靠 prompt 描述工具）
TOOLS_SCHEMA = [
    {"type": "function", "function": {
        "name": "add", "description": "两个数字相加",
        "parameters": {"type": "object",
                       "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                       "required": ["a", "b"]}}},
    {"type": "function", "function": {
        "name": "echo", "description": "原样返回文本",
        "parameters": {"type": "object",
                       "properties": {"text": {"type": "string"}},
                       "required": ["text"]}}},
]

# 2. 解析层：就是你第②步探针里那个 parse_fc_message，原样搬进来
# def parse_fc_message(msg) -> dict:
#     if msg.tool_calls:
#         tc = msg.tool_calls[0]
#         name = tc.function.name
#         if name not in ALLOWED_TOOLS:
#             return {"type": "action", "tool": name, "args": None, "unknown_tool": True}
#         try:
#             args = json.loads(tc.function.arguments or "{}")
#         except json.JSONDecodeError:
#             return {"type": "invalid", "tool": name,
#                     "reason": f"工具 '{name}' 的 arguments 不是合法 JSON: {tc.function.arguments!r}"}
#         if name == "add" and not ("a" in args and "b" in args):
#             return {"type": "invalid", "tool": name, "reason": f"add 缺少必填参数: {args!r}"}
#         return {"type": "action", "tool": name, "args": args}
#     answer = (msg.content or "").strip()
#     if not answer:
#         return {"type": "invalid", "reason": "模型既未调用工具也未输出任何文本（空帧）。"}
#     return {"type": "final", "answer": answer}

def parse_one_tool_call(tc) -> dict:
    """解析单个 tool_call，不再假设整帧只有一个。"""
    name = tc.function.name
    if name not in ALLOWED_TOOLS:
        return {"type": "action", "tool": name, "args": None, "unknown_tool": True}
    try:
        args = json.loads(tc.function.arguments or "{}")
    except json.JSONDecodeError:
        return {"type": "invalid", "tool": name,
                "reason": f"工具 '{name}' 的 arguments 不是合法 JSON: {tc.function.arguments!r}"}
    if name == "add" and not ("a" in args and "b" in args):
        return {"type": "invalid", "tool": name, "reason": f"add 缺少必填参数: {args!r}"}
    return {"type": "action", "tool": name, "args": args}

# 3. 内核：FC 必须用 messages 列表维护多轮协议态
def run_agent_fc(task: str, label: str = "") -> str:
    print(f"\n{'='*60}\n【{label}】\n任务: {task}\n{'='*60}")
    messages = [
        {"role": "system", "content": "你是严谨的助手，需要计算时调用工具，不要自行编造结果。"},
        {"role": "user", "content": task},
    ]
    failure_count = {}   # 熔断线
    last_key = None      # 去重线（仅成功后更新）

    for step in range(1, MAX_STEPS + 1):
        resp = llm_client.chat.completions.create(
            model=LLM_MODEL, temperature=0,
            messages=messages, tools=TOOLS_SCHEMA, tool_choice="auto",
        )
        msg = resp.choices[0].message
        messages.append(msg)   # 整帧入栈：content 和所有 tool_calls 都随它进历史

        # ★ D-②：统一取"模型顺带说的话"，None / "" / 纯空白一律归一
        side_text = (msg.content or "").strip()

        # --- 分支1：无 tool_calls，content 本身就是最终答案 ---
        if not msg.tool_calls:
            if not side_text:
                messages.append({"role": "user",
                                 "content": "模型既未调用工具也未输出任何文本（空帧）。请纠正后重试或直接作答。"})
                continue
            print(f"[第{step}步] final: {side_text}")
            return side_text

        # --- 分支2：有 tool_calls。此时 content 若是"边点菜边说的话"，只记录、不改变控制流 ---
        if side_text:
            print(f"[第{step}步] 模型顺带说明: {side_text}")   # ← ②的核心：把那句话捞出来
        print(f"[第{step}步] 收到 {len(msg.tool_calls)} 个并行 tool_calls")
        
        step_results = []   # 收集本步所有结果，用于打印和去重判断

        for tc in msg.tool_calls:
            cid = tc.id
            d = parse_one_tool_call(tc)
            print(f"  ├─ {cid[:8]}… decision: {d}")

            # 未知工具
            if d.get("unknown_tool"):
                err = f"工具 '{d['tool']}' 不存在，可用: {sorted(ALLOWED_TOOLS)}"
                messages.append({"role": "tool", "tool_call_id": cid, "content": err})
                failure_count[d["tool"]] = failure_count.get(d["tool"], 0) + 1
                step_results.append(err)
                continue

            
            # 参数无效
            if d["type"] == "invalid":
                messages.append({"role": "tool", "tool_call_id": cid,
                                 "content": f"参数无效: {d['reason']}"})
                t = d.get("tool")
                if t:
                    failure_count[t] = failure_count.get(t, 0) + 1
                    if failure_count[t] >= MAX_TOOL_RETRIES:
                        messages.append({"role": "user",
                                         "content": f"工具 {t} 已连续失败，禁止再调用，请换工具或直接作答。"})
                        failure_count[t] = 0
                step_results.append(d["reason"])
                continue

            # 去重检查（仅成功后更新 last_key，语义与 B/C 一致）
            tool = d["tool"]
            cur_key = f"{tool}:{sorted((d['args'] or {}).items())}"
            if cur_key == last_key:
                messages.append({"role": "tool", "tool_call_id": cid,
                                 "content": "你已用相同工具+参数执行过，请换思路或直接作答。"})
                step_results.append("重复调用被拦截")
                continue

            # 执行 + 超时封装
            try:
                result = run_tool_with_timeout(tool, d["args"])
                failure_count[tool] = 0
                last_key = cur_key
                messages.append({"role": "tool", "tool_call_id": cid, "content": str(result)})
                print(f"  └─ {cid[:8]}… Observation: {result}")
                step_results.append(result)
            except Exception as e:
                err_msg = f"工具执行出错: {type(e).__name__}: {e}"
                messages.append({"role": "tool", "tool_call_id": cid, "content": err_msg})
                print(f"  └─ {cid[:8]}… Observation: {e}")
                failure_count[tool] = failure_count.get(tool, 0) + 1
                if failure_count[tool] >= MAX_TOOL_RETRIES:
                    messages.append({"role": "user",
                                     "content": f"工具 {tool} 已连续失败 {failure_count[tool]} 次，已熔断，禁止再调用。"})
                    failure_count[tool] = 0
                step_results.append(err_msg)

        print(f"[第{step}步] 本步共处理 {len(step_results)} 个调用")

    print(f"MAX_STEPS({MAX_STEPS}) 熔断触发")
    return "任务未在最大步数内完成。"


if __name__ == "__main__":
    run_agent_fc(
        "先用一句话说明你打算怎么算，然后调用 add 工具计算 3+4。",
        "D-混合帧"
    )