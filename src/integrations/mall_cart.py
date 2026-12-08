import httpx


def _read_success_payload(response: httpx.Response) -> dict:
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("购物车接口返回了无效 JSON。") from exc

    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise RuntimeError("购物车接口返回异常。")
    return payload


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
        payload = _read_success_payload(response)

    items = payload.get("data")
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise RuntimeError("购物车响应缺少有效的条目列表。")
    return items


async def add_cart_item(
    authorization: str,
    sku_id: int,
    quantity: int,
    base_url: str = "http://127.0.0.1:8080",
) -> None:
    """为当前登录用户的购物车增加指定 SKU 的件数。"""
    if type(sku_id) is not int or not 1 <= sku_id <= 2**63 - 1:
        raise ValueError("SKU ID 必须是 Java Long 范围内的正整数。")
    if type(quantity) is not int or not 1 <= quantity <= 99:
        raise ValueError("增加的数量必须是 1 到 99 之间的整数。")

    async with httpx.AsyncClient(
        base_url=base_url, timeout=5.0, trust_env=False,
    ) as client:
        response = await client.post(
            "/api/v1/cart/items",
            headers={"Authorization": authorization},
            json={"skuId": sku_id, "quantity": quantity},
        )
        _read_success_payload(response)