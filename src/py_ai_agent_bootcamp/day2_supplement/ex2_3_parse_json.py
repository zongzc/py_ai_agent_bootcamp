"""Day2 补充练习 2.3: parse_json 兜底 + 自定义异常 + raise ... from e"""
import json
import re

_JSON_BLOCK_RE = re.compile(r"\{.*?\}")

# TODO 1: 定义自定义异常 SchemaParseError，继承 Exception
#         （企业里所有兜底解析失败都用专属异常，方便上层精准捕获）
class SchemaParseError(Exception):
    pass


def parse_json(s: str) -> dict:
    """
    兜底解析 JSON:
    1. 正常解析 → 返回 dict
    2. 失败则从字符串里抠出第一对 {...} 再解析
    3. 仍失败则抛 SchemaParseError, 并用 raise ... from e 保留原始异常链
    """
    # TODO 2: 第一步，尝试直接 json.loads(s)
    #         成功就 return；失败进入兜底
    original_exc = None
    try:
        return json.loads(s)
    except json.JSONDecodeError as e:
        original_exc = e


    # TODO 3: 第二步，用正则 r'\{.*\}' (非贪婪) 抠出第一对花括号内容
    #         抠到了再 json.loads；仍失败则 raise SchemaParseError(...) from 原始异常
    #         没抠到也抛 SchemaParseError（from 原始异常）
        # pattern = re.compile(r"\{.*?\}")
        # match = pattern.search(s)
        match = _JSON_BLOCK_RE.search(s)
        if match:
            json_str = match.group()
            try:
                return json.loads(json_str)
            except json.JSONDecodeError as e2:
                raise SchemaParseError("提取到花括号片段，但JSON解析依然失败") from original_exc
        else:
            raise SchemaParseError("字符串没有找到任何{}结构") from original_exc



if __name__ == "__main__":
    # 自检三例（手册原题）：
    #   '{"a":1}'                    → {'a': 1}
    #   '好的结果是 {"a":1} 希望有用' → {'a': 1}
    #   '乱七八糟'                   → 抛 SchemaParseError，且 __cause__ 不为 None
    test_cases = [
        '{"a":1}',
        '好的结果是 {"a":1} 希望有用',
        '乱七八糟',
    ]
    for tc in test_cases:
        try:
            result = parse_json(tc)
            print(f"✅ {tc!r} → {result}")
        except SchemaParseError as e:
            print(f"❌ {tc!r} → SchemaParseError: {e}")
            print(f"   异常链 __cause__: {type(e.__cause__).__name__}")