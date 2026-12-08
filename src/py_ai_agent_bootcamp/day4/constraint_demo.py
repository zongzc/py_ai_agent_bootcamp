"""Day4 点③: Field 约束 + 自定义校验器 —— 让 Pydantic 不只验类型，还验业务规矩"""
from pydantic import BaseModel, Field, field_validator, ValidationError


class CityForecastV2(BaseModel):
    # ① 用 Field 加「类型管不了」的取值约束
    city: str = Field(min_length=1)             # 城市名不能是空串
    current_temp: int = Field(ge=-60, le=60)    # 温度必须在地球合理区间 [-60, 60]
    # current_temp: int    # 温度必须在地球合理区间 [-60, 60]

    # ② 自定义校验器：写 Field 表达不了的跨字段/业务级规则
    @field_validator("current_temp")
    @classmethod
    def reject_suspicious_fahrenheit(cls, v: int) -> int:
        # 业务经验：若数值落在 80~120，极可能是 LLM 把华氏度当摄氏度吐了（没做单位转换）
        # if 80 <= v <= 120:
        #     raise ValueError(
        #         f"温度 {v} 落在华氏度高发区(80~120)，疑似 LLM 没换算单位，拒绝入库"
        #     )
        # return v
        if v == 50:
            raise ValueError("故意测试：50 这个数字我不收")
        return v


def parse(json_str: str) -> CityForecastV2 | None:
    try:
        return CityForecastV2.model_validate_json(json_str)
    except ValidationError as e:
        print(f"❌ 校验失败:\n{e}")
        return None


def main() -> None:
    print("--- 场景1：合规 —— 北京 22°C ---")
    obj = parse('{"city": "北京", "current_temp": 22}')
    if obj:
        print(f"✅ 通过: {obj.city} {obj.current_temp}°C")

    print("\n--- 场景2：越界 —— 上海 85°C（华氏当摄氏）---")
    parse('{"city": "上海", "current_temp": 85}')

    print("\n--- 场景3：空城市名 —— city='\\'' ---")
    parse('{"city": "", "current_temp": 22}')

    print("\n--- 场景4：Field放行(50∈[-60,60])，但validator拒绝 ---")
    parse('{"city": "广州", "current_temp": 50}')


if __name__ == "__main__":
    main()