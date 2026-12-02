"""Day3 点④: 带重试 + 超时兜底的异步 HTTP 请求"""
import asyncio
import random
import httpx

# 值得重试的状态码（暂时性故障）
RETRYABLE_STATUS = {429, 502, 503, 504}


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> dict:
    """
    发 GET 请求，遇到可重试错误时指数退避 + 抖动重试。
    超过 max_retries 次仍失败，抛出最后一次异常。
    """
    last_exc: Exception | None = None

    for attempt in range(max_retries + 1):          # 0,1,2,3 → 共 4 次尝试
        try:
            response = await client.get(url)

            # 4xx/5xx 里只有 RETRYABLE_STATUS 才重试
            if response.status_code in RETRYABLE_STATUS:
                raise httpx.HTTPStatusError(
                    f"Retryable status {response.status_code}",
                    request=response.request,
                    response=response,
                )

            response.raise_for_status()             # 其他 4xx/5xx 直接抛
            return response.json()

        except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as e:
            last_exc = e
            if attempt == max_retries:              # 最后一次也失败了
                raise                               # 把异常原样抛出去

            # 指数退避 + 抖动
            delay = base_delay * (2 ** attempt)     # 1s → 2s → 4s
            jitter = random.uniform(0, delay * 0.3)
            wait = delay + jitter
            print(f"  ⚠️ 第 {attempt+1} 次失败 ({type(e).__name__}), "
                  f"{wait:.1f}s 后重试...")
            await asyncio.sleep(wait)               # async sleep，不阻塞事件循环

    raise last_exc                                  # 理论上走不到，防御性兜底


async def main() -> None:
    # ✅ 正常请求用宽裕的超时（5 秒），这才是真实业务该用的值
    async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
        data = await fetch_with_retry(client, "https://echo.free.beeceptor.com/ok")
        print("成功:", data["path"])          # 这行这次一定会出现

    # ❌ 单独开一个「手抖 client」，超时设成 1 毫秒，专门用来制造失败
    async with httpx.AsyncClient(timeout=httpx.Timeout(0.001)) as slow_client:
        try:
            await fetch_with_retry(
                slow_client,
                "https://echo.free.beeceptor.com/ok",   # URL 无所谓，反正必超时
                max_retries=2,
                base_delay=0.5,
            )
        except httpx.TimeoutException:
            print("✅ 重试耗尽后正确抛出了 TimeoutException")


if __name__ == "__main__":
    asyncio.run(main())