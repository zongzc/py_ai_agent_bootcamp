import time
import functools

def log_time(level="INFO"):
    def decorator(func):
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = func(*args, **kwargs)
            cost = time.perf_counter() - start
            cost_ms = cost * 1000
            print(f"[{level}] 执行 {func.__name__}")
            print(f"[耗时] {func.__name__}: {cost_ms:.3f}ms")
            if cost_ms > 1:
                print(f"[警告] {func.__name__} 执行超过 1 毫秒！")
            return result
        # 关键：暴露被装饰函数的原始版本
        wrapper.__wrapped__ = func  # 手动添加__wrapped__属性
        # 或用functools.wraps自动处理（更推荐）：
        # functools.update_wrapper(wrapper, func)
        return wrapper
    return decorator

# 示例被装饰函数
@log_time(level="DEBUG")
def hello(name, age=18):
    """向某人打招呼"""
    print(f"hello {name} 执行了, age={age}")
    return "done"
@log_time(level="DEBUG")
def add(a, b):
    """两个数相加"""
    r = a + b
    print(f"a + b = {r}")
    return r
@log_time(level="DEBUG")
def boom():
    time.sleep(0.06)  # 故意让函数执行超过1ms
    print("boom 执行完毕")


# 调用装饰后的函数
print("--- 调用装饰后的函数 ---")
add(1, 3)
hello("Alice")
boom()

# 绕过装饰器：调用原始函数
print("\n--- 绕过装饰器：调用原始函数 ---")
# 原始add函数，装饰后的add.__wrapped__
original_add = add.__wrapped__
print("调用原始函数add")
original_add(10, 20)

#原始hello函数：装饰后的hello.__wrapped__
original_hello = hello.__wrapped__
print("\n调用原始函数hello: ")
original_hello("Bob", age=25)

# 原始boom函数：装饰后的boom.__wrapped__
original_boom = boom.__wrapped__
print("\n调用原始boom: ")
original_boom()  # 输出：boom 执行完毕（无日志，无警告）

print("\n===== 验证 =====")
print("add 本身是谁：", add)
print("add.__wrapped__ 是谁：", add.__wrapped__)
print("它俩是同一个吗？", add == add.__wrapped__)
print("add 的名字：", add.__name__)