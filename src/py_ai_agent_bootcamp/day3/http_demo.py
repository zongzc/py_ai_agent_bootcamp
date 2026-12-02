"""Day3 点③: httpx.AsyncClient 接真实 HTTP（国内可达地址版）"""
import asyncio
import httpx


async def fetch_json(client: httpx.AsyncClient, url: str) -> dict:
    """用传入的 client 发一个 GET 请求，返回 JSON 字典"""
    response = await client.get(url)           # 发出请求，await 期间让出控制权
    response.raise_for_status()                 # 4xx/5xx 直接抛异常
    return response.json()                      # 把响应体解析成 Python 字典


async def main() -> None:
    async with httpx.AsyncClient(timeout=10.0) as client:
        # timeout=10.0：10 秒没响应就报错，防止卡死
        # data = await fetch_json(client, "https://echo.free.beeceptor.com/sample?author=zzc")
        # print("返回的完整 JSON:")
        # print(data)
        # 把 main 里那一行换成下面这段，专门验证超时
        try:
            await client.get("https://echo.free.beeceptor.com/sample", timeout=0.001)
        except httpx.TimeoutException as e:
            print("触发超时了，异常类型: httpx.TimeoutException")
            print("错误信息:", e)
            print("错误信息:", e.args)


if __name__ == "__main__":
    asyncio.run(main())