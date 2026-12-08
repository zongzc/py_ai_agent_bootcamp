"""Day4 点②: 嵌套模型 + 列表 —— 解析多城市天气预报"""
from pydantic import BaseModel, ValidationError


class DailyWeather(BaseModel):
    date: str               # 某一天
    temperature: int        # 当天温度
    condition: str          # 天气状况：晴/雨/多云


class CityForecast(BaseModel):
    city: str
    current_temp: int
    # daily: list[DailyWeather]   # ★ 关键：字段本身是一个「嵌套模型」的列表
    daily: list[DailyWeather] = []  # ★ 关键：字段本身是一个「嵌套模型」的列表


class ForecastResponse(BaseModel):
    source: str                  # 数据来源
    results: list[CityForecast]  # ★ 多城市，每个又是一坨嵌套


def parse(json_str: str) -> ForecastResponse | None:
    try:
        return ForecastResponse.model_validate_json(json_str)
    except ValidationError as e:
        print(f"❌ 校验失败:\n{e}")
        return None

# ,
#           "daily": [
#             { "date": "12-02", "temperature": 22, "condition": "晴" },
#             { "date": "12-03", "temperature": 18, "condition": "雨" }
#           ]
def main() -> None:
    good = """
    {
      "source": "mock_api",
      "results": [
        {
          "city": "北京",
          "current_temp": 22
        },
        {
          "city": "上海",
          "current_temp": 25,
          "daily": [
            { "date": "12-02", "temperature": 25, "condition": "多云" }
          ]
        }
      ]
    }
    """
    obj = parse(good)
    if obj:
        print(f"来源: {obj.source}")
        beijing = obj.results[0]
        if len(beijing.daily) >= 2:              # ★ 先确认至少有2条，再取[1]
            d = beijing.daily[1]
            print(f"北京明天({d.date}): {d.temperature}°C, {d.condition}")
        else:
            print(f"北京逐日数据不足({len(beijing.daily)} 条)，跳过。")
    # if obj:
    #     # 注意怎么一层层取数：对象 -> 列表下标 -> 对象 -> 列表下标 -> 字段
    #     print(f"来源: {obj.source}")
    #     print(f"北京明天({obj.results[0].daily[1].date}): {obj.results[0].daily[1].temperature}°C, {obj.results[0].daily[1].condition}")


if __name__ == "__main__":
    main()