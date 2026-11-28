from typing import get_type_hints, Annotated

class Inject:
    pass

def test(db: Annotated[int, Inject()]):
    pass

print("==== __annotations__ 原样 ====")
print(test.__annotations__)

print("\n==== get_type_hints 默认（丢掉标签） ====")
print(get_type_hints(test))

print("\n==== get_type_hints include_extras=True（保留标签） ====")
res = get_type_hints(test, include_extras=True)
print(res)
print(res['db'].__metadata__)