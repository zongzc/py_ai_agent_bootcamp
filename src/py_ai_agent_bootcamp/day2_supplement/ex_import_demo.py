"""Day2 补充：验证 day2_supplement 包内相对导入"""

# TODO 1: 用相对导入从同包引入 ToolCall 和 parse_json
#         提示：from .xxx import yyy
from .ex2_1_toolcall import ToolCall
from .ex2_3_parse_json import parse_json, SchemaParseError


if __name__ == "__main__":
    # TODO 2: 用导入的 ToolCall 构造一个合法实例，打印 is_valid()
    # TODO 3: 用导入的 parse_json 解析 '结果是 {"x":99} 完毕'，打印结果
    #         两项都跑通 = 相对导入验证过关
    t1 = ToolCall(id="4", name="456", arguments={"d":"e",})
    print(t1.is_valid())

    test_cases = [
        '{"import":1}',
        '好的结果是 {"import":1} 希望有用',
        '乱七八糟什么都有！@#￥%……&',
    ]

    for tc in test_cases:
        try:
            result = parse_json(tc)
            print(f"{tc!r} + {result}")
        except SchemaParseError as e:
            print(f"{tc!r} -> SchemaParseError: {e}")
            print(f"异常链 __cause__: {type(e.__cause__).__name__}")
            

