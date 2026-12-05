import httpx


async def fetch_product_detail(
    spu_id: int,
    base_url: str = "http://127.0.0.1:8080",
) -> dict | None:
    """根据 SPU ID 查询商品详情。商品不存在时返回 None。"""
    async with httpx.AsyncClient(base_url=base_url, timeout=5.0, trust_env=False) as client:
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

async def fetch_product_page(
        keyword: str,
        page: int = 1,
        size: int = 5,
        base_url: str = "http://127.0.0.1:8080",
) -> dict:
    """按商品名称关键词查询一页商品。"""
    async with httpx.AsyncClient(base_url=base_url, timeout=5.0, trust_env=False) as client:
        response = await client.get(
            "/api/v1/product/page",
            params={"kw": keyword, "page": page, "size": size},
        )
        response.raise_for_status()
        payload = response.json()

    # 业务码是 200 时，返回 payload["data"]。
    # 其他业务码抛出 RuntimeError，带上业务码和消息。
    code = payload.get("code")
    if code == 200:
        data = payload.get("data")
        if not isinstance(data, dict):
            raise RuntimeError("商品列表响应缺少分页数据")
        if not isinstance(data.get("total"), int) or not isinstance(data.get("records"), list):
            raise RuntimeError("商品列表响应的 total 或 records 格式不正确")
        return data

    # 处理错误情况
    message = payload.get("message", "未知错误")
    raise RuntimeError(f"查询商品列表失败（业务码 {code}）：{message}")
