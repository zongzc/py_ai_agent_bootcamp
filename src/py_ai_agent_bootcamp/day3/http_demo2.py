"""Day3 点③: gather + AsyncClient 并发请求多个 URL"""
import asyncio
import time
import httpx

URLS = [
    "https://echo.free.beeceptor.com/a?x=1",
    "https://echo.free.beeceptor.com/b?x=2",
    "https://echo.free.beeceptor.com/c?x=3",
]


async def fetch_json(client: httpx.AsyncClient, url: str) -> dict:
    response = await client.get(url)
    response.raise_for_status()
    return response.json()


async def main() -> None:
    async with httpx.AsyncClient(timeout=10.0) as client:
        # 串行：一个一个发
        start = time.perf_counter()
        serial = [await fetch_json(client, u) for u in URLS]
        t_serial = time.perf_counter() - start

        # 并发：三个一起发，复用同一个 client
        start = time.perf_counter()
        concurrent = await asyncio.gather(*[fetch_json(client, u) for u in URLS])
        t_concurrent = time.perf_counter() - start

        print(f"串行总耗时: {t_serial:.2f}s")
        print(f"并发总耗时: {t_concurrent:.2f}s")
        print("并发结果顺序:", [d["path"] for d in concurrent])


if __name__ == "__main__":
    asyncio.run(main())