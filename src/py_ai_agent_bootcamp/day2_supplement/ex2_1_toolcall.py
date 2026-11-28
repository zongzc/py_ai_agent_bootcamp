"""Day2 补充练习 2.1: dataclass ToolCall + is_valid() 兜底校验"""
from dataclasses import dataclass


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict

    def is_valid(self) -> bool:
        # TODO 1: name 非空 且 arguments 是 dict → True，否则 False
        # if self.name and isinstance(self.arguments, dict):
        #     return True
        # return False
        return bool(self.name) and isinstance(self.arguments, dict)


if __name__ == "__main__":
    # TODO 2: 构造三个实例验证：
    #   合法 / name为空 / arguments不是dict
    # 分别打印 is_valid()，期望输出 True / False / False
    t1 = ToolCall(id="1", name="abc", arguments={"a":"b",})
    t2 = ToolCall(id="2", name="", arguments={"c":"d",})
    t3 = ToolCall(id="3", name="qwe", arguments="asd")

    print(t1.is_valid())
    print(t2.is_valid())
    print(t3.is_valid())