# fc_probe.py
import json
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

ALLOWED_TOOLS = {"echo", "add"}

# 直接复用你 .env 里那套配置（和 react.py 顶部一致）
client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL"),
)
MODEL = os.getenv("LLM_MODEL")   # 应为 qwen3.8-27b

# 把工具当"菜单"注册：name 是枚举，模型只能从这里选
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "add",
            "description": "两个数字相加",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "number", "description": "加数1"},
                    "b": {"type": "number", "description": "加数2"},
                },
                "required": ["a", "b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "echo",
            "description": "原样返回文本",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "description": "要回显的文本"}},
                "required": ["text"],
            },
        },
    },
]

def parse_fc_message(msg) -> dict:
    """把一帧 FC 回复翻译成 decision 字典（契约对齐 B 阶段 parse_llm_output）
    Returns:
      {"type":"action","tool":str,"args":dict}   要调工具
      {"type":"final","answer":str}              直接给答案
      {"type":"invalid","reason":str}            框架返回了但内容不可用
    """
    # 判断顺序铁律：先看 tool_calls，再看 content
    if msg.tool_calls:
        tc = msg.tool_calls[0]        # 第②步先只处理第一个；并行/多个留到第③步
        name = tc.function.name

        # 白名单前置：FC 也会偶发吐 schema 外的工具名，先拦
        if name not in ALLOWED_TOOLS:
            return {"type": "action", "tool": name, "args": None, "unknown_tool": True}

        # arguments 是 JSON 字符串，必须 loads，且必须包异常
        try:
            args = json.loads(tc.function.arguments or "{}")
        except json.JSONDecodeError as e:
            return {"type": "invalid", "tool": name,
                    "reason": f"工具 '{name}' 的 arguments 不是合法 JSON: {tc.function.arguments!r}"}

        # required 字段校验：schema 说要 a、b，模型也可能漏
        if name == "add" and not ("a" in args and "b" in args):
            return {"type": "invalid", "tool": name,
                    "reason": f"add 缺少必填参数，实际收到: {args!r}"}

        return {"type": "action", "tool": name, "args": args}

    # 没有 tool_calls → 模型选择直接说话
    answer = (msg.content or "").strip()
    if not answer:
        # 极端情况：既没调工具也没说话（空帧），交回喂纠偏，别让它默默过去
        return {"type": "invalid", "reason": "模型既未调用工具也未输出任何文本（空帧）。"}
    return {"type": "final", "answer": answer}

def probe(content, label):
    print(f"\n{'='*50}\n【{label}】{content}\n{'='*50}")
    resp = client.chat.completions.create(
        model=MODEL, temperature=0,
        tools=TOOLS_SCHEMA, tool_choice="auto",
        messages=[{"role": "user", "content": content}],
    )
    msg = resp.choices[0].message
    print(parse_fc_message(msg))

def main():
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        tools=TOOLS_SCHEMA,          # ← 交菜单
        tool_choice="auto",          # ← 让模型自己决定：点菜(调工具) 还是 直接说话
        # messages=[
        #     {"role": "user", "content": "帮我算 6 乘以 7。"},  # 故意给个 multiply 陷阱
        # ],
        messages=[
            {"role": "user", "content": "计算 100 + 200 的值。必须调用 add 工具完成，不要用 echo。"},
        ],
    )
    msg = resp.choices[0].message

    # 探针核心：把"三兄弟"原样摊开看
    print("=== content（模型直接说的话）===")
    print(repr(msg.content))

    print("\n=== tool_calls（模型点的菜，结构化单子）===")
    if msg.tool_calls:
        for tc in msg.tool_calls:
            d = parse_fc_message(msg)
            print("\n=== decision（抽出来的结构化决策）===")
            print(d)
            # print("函数名:", tc.function.name)
            # print("参数原始串:", tc.function.arguments)
            # print("参数解析后:", json.loads(tc.function.arguments))
    else:
        print("（空——模型这帧没调工具，只是说话）")

    # qwen3.8-27b 特有坑：思考模式把推理过程放这，不在 content
    print("\n=== reasoning_content（思考链，可能为空或很长）===")
    print(repr(getattr(msg, "reasoning_content", None)))

    probe("计算 100 + 200 的值。必须调用 add 工具完成，不要用 echo。", "用例A-必调工具→action")
    probe("你好，你是谁？", "用例B-闲聊→final")   # 这种它没理由调工具，应返回 final

if __name__ == "__main__":
    main()