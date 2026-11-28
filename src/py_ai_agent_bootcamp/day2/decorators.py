import functools

def retry(times=3,exceptions=(ValueError,)):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for i in range(times):
                try:
                    print(f"[retry] 第 {i+1}/{times} 次尝试")
                    return func(*args, **kwargs)
                except exceptions as e:
                    print(f"[retry] 失败 {type(e).__name__}: {e}")
                    if i == times - 1:
                        print(f"已达最大尝试次数，向上抛出异常")
                        raise
        return wrapper
    return decorator

@retry(times=3, exceptions=(ValueError,))
def flaky_divide(a, b):
    """可能失败的除法"""
    if b == 0:
        raise ValueError("除零")
    return a / b

# 测试用例（你自己跑通再贴）
try:
    flaky_divide(10, 0)   # 应打印 3 次重试日志，最终抛 ValueError
except ValueError as e:
    print(f"捕获到预期异常：{e}")

print(flaky_divide(10, 2))   # 应返回 5.0，无重试日志
print(flaky_divide.__name__)  # 应是 "flaky_divide" 而非 "wrapper"
                
