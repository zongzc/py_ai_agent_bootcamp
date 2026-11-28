import functools
import asyncio
import time  # 顶部加上

def retry(max_attempts=3, exceptions=(Exception,), backoff=0):
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                for i in range(max_attempts):
                    try:
                        print(f"[retry:async] 第 {i+1}/{max_attempts} 次尝试")
                        return await func(*args, **kwargs)
                    except exceptions as e:
                        print(f"[retry:async] 失败 {type(e).__name__}: {e}")
                        if i == max_attempts - 1:
                            print(f"[retry:async] 已达最大尝试次数，向上抛出异常")
                            raise
                        # TODO: 等待 backoff * (2 ** i) 秒，并打印日志
                        print(f"[retry:async] 等待 {backoff * (2 ** i):.2f}s 后重试 ")
                        await asyncio.sleep(backoff * (2 ** i))
            return async_wrapper
        else:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                for i in range(max_attempts):
                    try:
                        print(f"[retry:sync] 第 {i+1}/{max_attempts} 次尝试")
                        return func(*args, **kwargs)
                    except exceptions as e:
                        print(f"[retry:sync] 失败 {type(e).__name__}: {e}")
                        if i == max_attempts - 1:
                            print(f"[retry:sync] 已达最大尝试次数，向上抛出异常")
                            raise
                        # TODO: 等待 backoff * (2 ** i) 秒，并打印日志
                        print(f"[retry:sync] 等待 {backoff * (2 ** i):.2f}s 后重试 ")
                        time.sleep(backoff * (2 ** i))
            return wrapper
    return decorator

def timing(func):
    if asyncio.iscoroutinefunction(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                print(f"[timing:async] {func.__name__} 耗时 {(time.time() - start_time):.2f}s")
        return wrapper
    else:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                print(f"[timing:sync] {func.__name__} 耗时 {(time.time() - start_time):.2f}s")
        return wrapper


# ===== 步骤 5 测试：装饰器叠加 =====

@retry(max_attempts=3, backoff=0.1)
@timing
def flaky_with_timing():
    time.sleep(0.2)          # 模拟工作耗时
    raise ValueError("叠加测试")

try:
    flaky_with_timing()
except ValueError:
    pass

print("=" * 60)
@timing
@retry(max_attempts=3, backoff=0.1)
def flaky_with_timing2():
    time.sleep(0.2)
    raise ValueError("叠加测试2")

try:
    flaky_with_timing2()
except ValueError:
    pass