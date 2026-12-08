"""Day4 总验收：结构化输出全链路（反序列化校验→嵌套→约束→序列化→失败重试抛异常）"""
from pydantic import BaseModel, Field, ValidationError, field_validator

# ── 复用你已写过的模型，按下面要求拼进来 ──
class DailyWeather(BaseModel):          # 嵌套子模型
    date: str
    condition: str

# 再加第 3 个模型，凑够 ≥3 个 BaseModel 子类
# ─────────────────────────────────────────
class CityForecast(BaseModel):
    is_raining: bool
    wind_scale: int = Field(ge=0, le=17)

class ForecastResponse(BaseModel):      # ≥3 个模型之一
    city: str = Field(min_length=1)
    temperature: int = Field(ge=-60, le=200)
    daily: list[DailyWeather] = Field(default_factory=list)  # ← 这里必须 default_factory
    current: CityForecast

    @field_validator("temperature")
    @classmethod
    def reject_fahrenheit(cls, v: int) -> int:
        if 80 <= v <= 120:
            raise ValueError(f"{v} 落在华氏高发区，疑似没换算单位")
        return v                        # ★ 别忘，忘了变 None

class ParseFailedError(Exception):
    """重试后仍解析失败，抛给上层决定熔断（呼应 Day2 自定义异常）"""
    def __init__(self, message: str, raw: str = "", attempts: int = 0):
        super().__init__(message)
        self.raw = raw
        self.attempts = attempts

def parse_forecast_with_retry(
    raw: str, *, max_attempts: int = 2
) -> ForecastResponse:
    if max_attempts < 1:
        raise ValueError(f"max_attempts 必须 ≥ 1，当前收到 {max_attempts}")
    last_exc: ValidationError | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return ForecastResponse.model_validate_json(raw)   # 成功才 return
        except ValidationError as e:
            last_exc = e
            print(f"⚠️ 第 {attempt} 次解析失败: {e.errors()}，准备重试…")
            # 真实 Agent 这里会把报错坐标回喂 LLM 重生；今天拿同一份坏串跑兜底路径
    # ★ 关键三件事：① 绝不 return None ② raise 自定义异常 ③ from last_exc 留住底层
    raise ParseFailedError(f"连续 {max_attempts} 次仍解析失败",
                           raw=raw,
                           attempts=max_attempts,
    ) from last_exc


def main() -> None:
    # 1) 喂一份「注定解析不了的坏 JSON」，跑出 ⚠️→⚠️→raise 这条链
    bad_raw = '{"city":"Beijing","temperature":90,"daily":[],"current":{"is_raining":false,"wind_scale":3}}'
    try:
        parse_forecast_with_retry(bad_raw, max_attempts=2)
    except ParseFailedError as e:
        print(f"捕获业务异常：{e}")
        print(f"底层原因：{type(e.__cause__).__name__}: {e.__cause__}")
    # 2) 末尾打印一个模型的 model_json_schema()，标出它的 required
    schema = ForecastResponse.model_json_schema()
    print("\n=== ForecastResponse JSON Schema ===")
    print("required:", schema.get("required", []))

if __name__ == "__main__":
    main()