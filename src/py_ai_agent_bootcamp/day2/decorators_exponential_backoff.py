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


# ===== 步骤 4 测试：指数退避 =====

@retry(max_attempts=3, backoff=0.5)   # 0.5s, 1s, 2s
def slow_fail():
    raise ValueError("退避测试")

import time
start = time.time()
try:
    slow_fail()
except ValueError:
    elapsed = time.time() - start
    print(f"同步总耗时: {elapsed:.2f}s")   # 应约 1.5s (0.5 + 1.0)


@retry(max_attempts=3, backoff=0.5)
async def slow_fail_async():
    raise ValueError("异步退避测试")

async def main2():
    start = time.time()
    try:
        await slow_fail_async()
    except ValueError:
        elapsed = time.time() - start
        print(f"异步总耗时: {elapsed:.2f}s")   # 应约 1.5s

asyncio.run(main2())