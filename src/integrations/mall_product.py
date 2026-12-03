import httpx


async def fetch_product_detail(
    spu_id: int,
    base_url: str = "http://127.0.0.1:8080",
) -> dict | None:
    """根据 SPU ID 查询商品详情。商品不存在时返回 None。"""
    async with httpx.AsyncClient(base_url=base_url, timeout=5.0) as client:
        response = await client.get(f"/api/v1/product/{spu_id}")
        response.raise_for_status()
        payload = response.json()

    code = payload["code"]
    if code == 10201:
        return None
    if code != 200:
        message = payload["message"]
        raise RuntimeError(f"查询商品 {spu_id} 失败（业务码 {code}）：{message}")

    detail = payload["data"]
    if not isinstance(detail, dict):
        raise RuntimeError(f"商品 {spu_id} 的响应缺少有效的详情数据")
    return detail
