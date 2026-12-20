"""Day5：ReAct 循环 + B阶段自愈防御（脊椎版）。
运行：
    uv run python -m py_ai_agent.bootcamp.day5.react
"""
from pydantic import BaseModel
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import time
import os
import re
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

llm_client = OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.environ["LLM_BASE_URL"],
)
LLM_MODEL = os.environ["LLM_MODEL"]

STEP_TIMEOUT_SECONDS = 3
ALLOWED_TOOLS = {"echo", "add"}  # finish 不走 run_tool，不进白名单
MAX_TOOL_RETRIES = 3            # B阶段新增：同一工具连续失败上限

SYSTEM_PROMPT = """你是一个使用 ReAct 模式的智能助手。你必须严格按照以下格式输出，不要输出任何其他内容。

## 可用工具
- echo: 原样返回输入内容。参数格式：任意字符串
- add: 计算两个数字的和。参数格式：两个数字用+连接，例如 "2+3"
- finish: 任务完成时调用，参数为你要返回的最终答案

## 输出格式（二选一，严格遵守）
格式A (需要调用工具时) :
Thought: 你的思考过程
Action: 工具名称
Action Input: 工具参数

格式B (任务完成时) :
Thought: 你的思考过程
Final Answer: 最终答案

## 禁止事项
- 禁止编造不存在的工具名
- 禁止在格式外输出任何解释、markdown标记或多余文字
- 禁止一次输出多个 Action
- 禁止使用中文冒号，必须用英文冒号加空格

重要规则：
- 如果某个工具连续失败超过2次，不要再尝试调用它，直接给出 Final Answer 说明情况。
- Action Input 必须是纯文本或逗号分隔的数字，不要使用代码块标记。"""


class MaxStepsExceededError(Exception):
    pass


class AgentDecision(BaseModel):
    """旧契约，main()/real_llm()/mock_llm() 仍用它，待你统一清理。"""
    thought: str
    action: str
    action_input: str


def parse_llm_output(text: str) -> dict:
    """解析 LLM 输出，返回结构化决策（不抛异常，全走返回值分支）。

    Returns:
        {"type": "action", "thought", "tool", "args"}                      合法动作
        {"type": "action", "thought", "tool", "args": None, "unknown_tool": True}  工具不在白名单
        {"type": "final",  "thought", "answer"}                            收工
        {"type": "invalid", "tool"(可选), "reason"}                        格式/参数非法
    """
    thought_match = re.search(r"Thought:\s*(.*?)(?=\n(?:Action|Final Answer)|$)", text, re.DOTALL)
    thought = thought_match.group(1).strip() if thought_match else ""

    final_match = re.search(r"Final\s*Answer\s*[:：]\s*(.*)", text, re.DOTALL)
    if final_match:
        return {"type": "final", "thought": thought, "answer": final_match.group(1).strip()}

    action_match = re.search(r"Action\s*[:：]\s*(\w+)", text)
    input_match = re.search(r"Action\s*Input\s*[:：]\s*(.+)", text)

    if not action_match:
        return {"type": "invalid",
                "reason": f"输出既无 'Action:' 也无 'Final Answer:'，无法解析。实际收到: {text[:100]}"}

    tool_name = action_match.group(1)
    raw_input = input_match.group(1).strip() if input_match else ""

    if tool_name not in ALLOWED_TOOLS:
        return {"type": "action", "thought": thought, "tool": tool_name,
                "args": None, "unknown_tool": True}

    args = _extract_args(tool_name, raw_input)
    if args is None:
        return {"type": "invalid", "tool": tool_name,
                "reason": f"工具 '{tool_name}' 参数非法: '{raw_input}'。add 需两个数字(如 '100+200')，echo 接受任意文本。"}

    return {"type": "action", "thought": thought, "tool": tool_name, "args": args}


def _extract_args(tool_name: str, raw: str):
    """把原始参数字符串解析成结构化 args；add 严格校验数字，非法返回 None。"""
    if tool_name == "add":
        for sep in (",", "+"):
            parts = [p.strip() for p in raw.split(sep)]
            if len(parts) == 2 and all(p and p.replace(".", "").replace("-", "").isdigit() for p in parts):
                return {"a": float(parts[0]), "b": float(parts[1])}
        return None
    if tool_name == "echo":
        return {"text": raw}
    return None


MAX_STEPS = 5


def run_tool_with_timeout(name: str, args: dict) -> str:
    """带超时的工具调用包装器。签名改为吃结构化 args（与 parse 输出对齐）。"""
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(run_tool, name, args)
        try:
            return future.result(timeout=STEP_TIMEOUT_SECONDS)
        except FuturesTimeoutError:
            raise TimeoutError(
                f"工具 {name} 执行超时（>{STEP_TIMEOUT_SECONDS}s），强制中断。args={args!r}"
            )


def run_tool(name: str, args: dict) -> str:
    """腿：接收 parse 解析好的结构化参数，不再自己 split 字符串。"""
    if name == "add":
        # time.sleep(10)   # 验 Timeout 时临时打开，验完务必注释回去
        s = args["a"] + args["b"]
        return str(int(s)) if s == int(s) else str(s)
    if name == "echo":
        return args["text"]
    print(f"未知工具: {name}")
    return ""


def run_agent(task: str, label: str = "") -> str:
    """B阶段：带三层自愈的 ReAct 主循环。沿用 observations 字符串架构（不是 messages 列表）。"""
    print(f"\n{'='*60}\n【{label}】\n任务: {task}\n{'='*60}")
    observations = f"\n[任务] {task}"
    failure_count = {}
    last_key = None

    for step in range(1, MAX_STEPS + 1):
        resp = llm_client.chat.completions.create(
            model=LLM_MODEL, temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"当前第{step}步。\n{observations}\n请决定下一步。"},
            ],
        )
        raw = resp.choices[0].message.content
        print(f"  [原始输出] {raw!r}")

        d = parse_llm_output(raw)
        print(f"[第{step}步] Thought: {d.get('thought', '')}")

        if d["type"] == "final":
            print(f"正常完成: {d['answer']}")
            return d["answer"]

        if d["type"] == "invalid":
            obs = f"格式/参数错误: {d['reason']}"
            print(f"[第{step}步] Observation: {obs}")
            observations += f"\nObservation: {obs}"
            t = d.get("tool")
            if t:
                failure_count[t] = failure_count.get(t, 0) + 1
                if failure_count[t] >= MAX_TOOL_RETRIES:
                    observations += "\nObservation: 该工具已连续失败，禁止再调用，请改用其它工具或直接 Final Answer。"
                    failure_count[t] = 0
            last_key = f"invalid:{d['reason'][:30]}"
            continue

        tool = d["tool"]

        if d.get("unknown_tool"):
            obs = f"工具 '{tool}' 不存在！可用工具只有: {sorted(ALLOWED_TOOLS)}"
            print(f"[第{step}步] Observation: {obs}")
            observations += f"\nObservation: {obs}"
            failure_count[tool] = failure_count.get(tool, 0) + 1
            continue

        cur_key = f"{tool}:{sorted((d['args'] or {}).items())}"
        if cur_key == last_key:
            obs = "你已用相同工具+参数执行过一次。请换思路：改参数、换工具，或直接 Final Answer。"
            print(f"[第{step}步] Observation: {obs}")
            observations += f"\nObservation: {obs}"
            continue

        try:
            result = run_tool_with_timeout(tool, d["args"])
            failure_count[tool] = 0
            last_key = cur_key
            observations += f"\nObservation: {result}"
            print(f"[第{step}步] Observation: {result}")
        except Exception as e:
            msg = f"工具执行出错: {type(e).__name__}: {e}"
            print(f"[第{step}步] Observation: {msg}")
            observations += f"\n{msg}"
            failure_count[tool] = failure_count.get(tool, 0) + 1
            if failure_count[tool] >= MAX_TOOL_RETRIES:
                observations += (f"\nObservation: 工具 '{tool}' 已连续失败 {failure_count[tool]} 次，已熔断。"
                                 f"禁止再调用它，请换工具或直接给出 Final Answer（不要绕过工具自己编答案）。")
                failure_count[tool] = 0

    print(f"MAX_STEPS({MAX_STEPS})熔断触发")
    return "任务未在最大步数内完成。"


# ==== 以下为旧入口（AgentDecision 契约），待你统一清理。跑 B 阶段请用 run_agent，不要跑 main()。====
def mock_llm(step: int, observations: str) -> AgentDecision:
    if step == 1:
        return AgentDecision(thought="先 echo 一下起始词", action="echo", action_input="起始词")
    return AgentDecision(thought="我要飞", action="fly_to_moon", action_input="月球")


def real_llm(step: int, observations: str) -> AgentDecision:
    user_prompt = (f"当前是第 {step} 步。\n\n"
                   f"{('你已经执行过的步骤和结果:' + observations) if observations else '这是第一步。'}\n\n"
                   f"请决定下一步动作，严格遵守输出格式。")
    resp = llm_client.chat.completions.create(
        model=LLM_MODEL,
        messages=[{"role": "system", "content": SYSTEM_PROMPT},
                  {"role": "user", "content": user_prompt}],
        temperature=0,
    )
    raw_output = resp.choices[0].message.content
    print(f"  [LLM原始输出] {raw_output!r}")
    return parse_llm_output(raw_output)


def main() -> None:
    task = "先 echo 'hello agent'，再计算 3+5，最后用 finish 返回答案"
    run_agent(task, label="react 自检")


if __name__ == "__main__":
    main()
