"""Day3 点②: async/await 完整示例，先跑通理解"""
import asyncio
import time


async def brew_coffee(name: str, seconds: float) -> str:
    print(f"[{time.strftime('%H:%M:%S')}] {name} 开始煮...")
    await asyncio.sleep(seconds)          # ← 让出控制权，事件循环可以去跑别的协程
    print(f"[{time.strftime('%H:%M:%S')}] {name} 煮好了!")
    return f"{name} done"


async def main() -> None:
    # === 串行：一个做完再做下一个 ===
    start = time.perf_counter()
    r1 = await brew_coffee("美式", 1.0)   # 等 1 秒，期间整个 main 暂停
    r2 = await brew_coffee("拿铁", 2.0)   # 再等 2 秒
    print(f"串行总耗时: {time.perf_counter() - start:.2f}s, 结果: {[r1, r2]}")
    # 预期 ≈ 3.0s，结果顺序 ['美式 done', '拿铁 done']

    # === 并发：两个一起开始，取最长那个的时间 ===
    start = time.perf_counter()
    results = await asyncio.gather(
        brew_coffee("美式", 1.0),
        brew_coffee("拿铁", 2.0),
    )
    print(f"并发总耗时: {time.perf_counter() - start:.2f}s, 结果: {results}")
    # 预期 ≈ 2.0s，结果顺序严格 ['美式 done', '拿铁 done']（和 gather 参数顺序一致）


if __name__ == "__main__":
    asyncio.run(main())   # ← 程序入口：创建事件循环，跑 main 协程，跑完关循环