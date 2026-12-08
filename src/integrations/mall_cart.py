import httpx


async def fetch_cart_items(
    authorization: str,
    base_url: str = "http://127.0.0.1:8080",
) -> list[dict]:
    """通过商城网关获取当前登录用户的购物车。"""
    async with httpx.AsyncClient(
        base_url=base_url, timeout=5.0, trust_env=False,
    ) as client:
        response = await client.get(
            "/api/v1/cart",
            headers={"Authorization": authorization},
        )
        response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("购物车接口返回了无效 JSON。") from exc

    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise RuntimeError("购物车接口返回异常。")

    items = payload.get("data")
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise RuntimeError("购物车响应缺少有效的条目列表。")

    return items