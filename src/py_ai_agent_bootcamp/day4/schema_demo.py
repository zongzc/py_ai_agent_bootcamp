"""Day4 点④: 序列化(model_dump) + 导出 JSON Schema(model_json_schema)"""
from datetime import datetime
from pydantic import BaseModel, Field, ValidationError


class CityForecast(BaseModel):
    city: str = Field(min_length=1)
    temperature: int = Field(ge=-60, le=60)        # ← 这个 ge/le 会进 Schema
    updated_at: datetime                           # 给序列化埋个"坑"：datetime 怎么变？
    # updated_at: datetime | None = None           # 若改 datetime | None = None，required 里 updated_at 会消失
    

def main() -> None:
    # 用 dict 构造一个干净对象（相当于已经过完"进门安检"）
    obj = CityForecast(
        city="北京",
        temperature=22,
        updated_at=datetime(2026, 12, 3, 20, 30, 0),
    )

    # ── 动作1：对象 → dict（出门打包）──
    as_dict_py  = obj.model_dump()              # 默认 python 模式
    as_dict_js  = obj.model_dump(mode="json")   # json 模式
    print("1) py model_dump() ->", as_dict_py)
    print("1) js model_dump() ->", as_dict_js)
    print("1) python 模式 updated_at:", type(as_dict_py["updated_at"]).__name__)  # datetime
    print("   json   模式 updated_at:", type(as_dict_js["updated_at"]).__name__)  # str
    # print("1) model_dump() ->", as_dict)
    # print("   updated_at 的类型:", type(as_dict["updated_at"]).__name__)   # datetime（还是对象）

    # ── 动作2：对象 → JSON 字符串，注意 mode="json" ──
    as_json = obj.model_dump_json()
    print("\n2) model_dump_json() ->", as_json)   # datetime 自动变 ISO 字符串 "2026-12-03T20:30:00"

    # ── 动作3：把模型导成"说明书"(JSON Schema)，这就是喂回 LLM 的东西 ──
    schema = CityForecast.model_json_schema()
    print("\n3) model_json_schema() 关键字段：")
    print("   required（必填清单）:", schema.get("required"))
    print("   temperature 约束:", schema["properties"]["temperature"])   # 看 ge/le 怎么进来

    # ── 动作4：round-trip，证明 dump/validate 互逆 ──
    rebuilt = CityForecast.model_validate(as_dict_py)
    print("\n4) py 用 model_dump 出的 dict 再 model_validate 回来:", rebuilt.city, rebuilt.temperature)
    rebuilt = CityForecast.model_validate(as_dict_js)
    print("\n4) js 用 model_dump 出的 dict 再 model_validate 回来:", rebuilt.city, rebuilt.temperature)
    


if __name__ == "__main__":
    main()