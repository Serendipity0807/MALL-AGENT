import httpx
from langchain_core.tools import tool

from src.integrations.mall_product import fetch_product_detail, fetch_product_page


async def _lookup_product_detail(spu_id: int) -> dict:
    try:
        detail = await fetch_product_detail(spu_id)
    except (httpx.HTTPError, RuntimeError):
        return {
            "status": "error",
            "spu_id": spu_id,
            "message": "商品查询暂时失败，请稍后重试。",
        }

    if detail is None:
        return {
            "status": "not_found",
            "spu_id": spu_id,
            "message": f"未找到 SPU ID 为 {spu_id} 的商品",
        }

    return {
        "status": "found",
        "spu_id": spu_id,
        "name": detail.get("name", ""),
        "skus": detail.get("skus", []),
    }


@tool
async def get_product_detail(spu_id: int) -> dict:
    """根据商品 SPU ID 查询商品名称和 SKU。SKU 的价格单位是分。"""
    return await _lookup_product_detail(spu_id)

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

@tool
async def compare_product_budget(spu_id: int, budget_yuan: int) -> dict:
    """按商品 SPU ID 和非负整数元预算比较各 SKU 的当前价格。"""
    if budget_yuan < 0:
        return {"status": "error", "message": "预算不能小于 0 元。"}

    detail = await _lookup_product_detail(spu_id)
    if detail["status"] != "found":
        return detail

    budget_fen = budget_yuan * 100
    comparisons = []

    for sku in detail["skus"]:
        price_fen = sku.get("price")
        if price_fen is None:
            difference_fen = None
            within_budget = None
        else:
            difference_fen = budget_fen - price_fen
            within_budget = difference_fen >= 0

        comparisons.append({
            "sku_id": sku["id"],
            "spec": sku["spec"],
            "price_fen": price_fen,
            "difference_fen": difference_fen,
            "within_budget": within_budget,
        })

    return {
        "status": "ok",
        "spu_id": spu_id,
        "name": detail["name"],
        "budget_fen": budget_fen,
        "comparisons": comparisons,
    }