import httpx
from langchain_core.tools import tool

from src.integrations.mall_product import fetch_product_detail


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