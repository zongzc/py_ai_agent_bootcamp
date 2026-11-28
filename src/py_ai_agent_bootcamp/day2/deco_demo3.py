import functools
import time


def log_time(level="INFO"):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # 根据level打印不同前缀
            if level == "DEBUG":
                print(f"[DEBUG] 进入 {func.__name__}, 参数 args={args}, kwargs={kwargs}")
            else:
                print(f"[INFO] 执行 {func.__name__}")

            # 计时 + 异常保护
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                cost = time.perf_counter() - start
                cost_ms = cost * 1000
                print(f"[耗时] {func.__name__}: {cost_ms:.3f}ms")
                # 4. 慢函数告警（阈值 1ms，方便你看到效果）
                if cost_ms > 1:
                    print(f"[警告] {func.__name__} 执行超过 1 毫秒！")
        return wrapper
    return decorator

@log_time(level="DEBUG")
def hello(name, age=18):
    """向某人打招呼"""
    print(f"hello {name} 执行了, age={age}")
    return "done"

@log_time()
def add(a, b):
    """两个数相加"""
    r = a + b
    print("a + b = ", r)
    return r

@log_time(level="DEBUG")
def boom():
    time.sleep(0.05)
    raise ValueError("故意报错")


if __name__ == "__main__":
    print(hello("张三", age=20))
    print(add(1, 2))

    print(hello.__name__, hello.__doc__)
    try:
        boom()
    except ValueError as e:
        print(f"捕获到: {e}")
