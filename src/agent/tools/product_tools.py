import httpx
from langchain_core.tools import tool

from src.integrations.mall_product import fetch_product_detail, fetch_product_page


@tool
async def get_product_detail(spu_id: int) -> dict:
    """根据商品 SPU ID 查询商品名称和 SKU。SKU 的价格单位是分。"""
    try:
        detail = await fetch_product_detail(spu_id)
    except (httpx.HTTPError, RuntimeError):
        return {
            "status": "error",
            "spu_id": spu_id,
            "message": "商品查询暂时失败，请稍后重试。",
        }

    # 1. 商品不存在时
    if detail is None:
        return {
            "status": "not_found",
            "spu_id": spu_id,
            "message": f"未找到 SPU ID 为 {spu_id} 的商品"
        }

    # 2. 查到商品时
    # 使用 .get() 防止后端漏传字段导致 KeyError
    return {
        "status": "found",
        "spu_id": spu_id,
        "name": detail.get("name", ""),
        "skus": detail.get("skus", []),
    }

@tool
async def search_products(keyword: str) -> dict:
    """按商品名称或型号搜索候选商品，最多返回 5 条。"""
    keyword = keyword.strip()
    if not keyword:
        return {"status": "error", "message": "请提供商品名称或型号。"}

    try:
        # 默认 size=5，所以最多返回 5 条
        page = await fetch_product_page(keyword)
    except (httpx.HTTPError, RuntimeError):
        return {"status": "error", "message": "商品搜索暂时失败，请稍后重试。"}

    products = []
    for item in page["records"]:
        min_price_fen = item["minPrice"] if item.get("minSkuId") is not None else None
        products.append({
            "spu_id": item["id"],
            "name": item["name"],
            "min_price_fen": min_price_fen,
        })

    return {"status": "ok", "total": page["total"], "products": products}