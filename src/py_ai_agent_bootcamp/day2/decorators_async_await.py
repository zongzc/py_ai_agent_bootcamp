import functools
import asyncio

def retry(max_attempts=3, exceptions=(Exception,)):
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                # TODO: 异步重试逻辑
                for i in range(max_attempts):
                    try:
                        print(f"[retry:async] 第 {i+1}/{max_attempts} 次尝试")
                        return await func(*args, **kwargs)
                    except exceptions as e:
                        print(f"[retry:async] 失败 {type(e).__name__}: {e}")
                        if i == max_attempts -1:
                            print(f"[retry:async] 已达最大尝试次数，向上抛出异常")
                            raise
            return async_wrapper
        else:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # TODO: 你已写好的同步逻辑
                for i in range(max_attempts):
                    try:
                        print(f"[retry:sync] 第 {i+1}/{max_attempts} 次尝试")
                        return func(*args, **kwargs)
                    except exceptions as e:
                        print(f"[retry:sync] 失败 {type(e).__name__}: {e}")
                        if i == max_attempts - 1:
                            print(f"[retry:sync] 已达最大尝试次数，向上抛出异常")
                            raise
            return wrapper
    return decorator

@retry(max_attempts=3, exceptions=(ValueError,))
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
# 用例 4：TypeError 不在重试范围内，应该只尝试 1 次
try:
    flaky_divide("10", 2)   # TypeError
except TypeError as e:
    print(f"捕获到不重试的异常: {e}")
                

# ===== 步骤 2 测试 =====

@retry(max_attempts=3)
async def flaky_async(a, b):
    if b == 0:
        raise ValueError("异步除零")
    return a / b


async def main():
    # 用例 1：异步成功
    print("异步结果:", await flaky_async(10, 2))

    # 用例 2：异步失败 3 次
    try:
        await flaky_async(10, 0)
    except ValueError as e:
        print(f"捕获到异步异常: {e}")

    # 用例 3：元信息保留
    print("异步函数名:", flaky_async.__name__)


asyncio.run(main())