"""Day4 点①: Pydantic 基础 - 解析 LLM 返回的 JSON 字符串"""
from pydantic import BaseModel, ValidationError


# 1. 定义「标准餐盒」（数据模型）
class WeatherResponse(BaseModel):
    city: str               # 必填，字符串
    temperature: int        # 必填，整数
    is_raining: bool        # 必填，布尔值
    description: str | None = None      # 若 LLM 没返回这个字段会报错吗？（留给验证任务踩坑B）


def parse_llm_output(json_str: str) -> WeatherResponse | None:
    """把 LLM 返回的 JSON 字符串解析成 WeatherResponse；失败打印错误并返回 None。"""
    try:
        # Pydantic V2 核心方法：直接把 JSON 字符串转成对象，并自动校验类型
        return WeatherResponse.model_validate_json(json_str)
    except ValidationError as e:
        print(f"❌ 校验失败，LLM 吐了脏数据:\n{e}")
        return None


def main() -> None:
    # ✅ 场景1：LLM 乖乖返回了完美的 JSON
    good_json = """
    { "city": "北京", "temperature": 22, "is_raining": false }
    """
    print("--- 场景1：完美数据 ---")
    obj1 = parse_llm_output(good_json)
    if obj1:
        print(f"成功解析！城市: {obj1.city}, 温度: {obj1.temperature}")
        # 💡 在 IDE 里敲 obj1. 看有没有自动补全——这就是强类型的开发体验

    # ❌ 场景2：LLM 幻觉了，温度给了字符串、is_raining 给了中文
    bad_json = """
    { "city": "上海", "temperature": "有点热", "is_raining": "不知道" }
    """
    print("\n--- 场景2：脏数据 ---")
    obj2 = parse_llm_output(bad_json)
    if obj2 is None:
        print("拦截成功，脏数据没有流入后续业务逻辑。")


if __name__ == "__main__":
    main()