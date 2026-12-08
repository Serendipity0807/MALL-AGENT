import httpx
from langchain_core.tools import BaseTool, tool
from pydantic import StrictInt

from src.integrations.mall_cart import fetch_cart_items, add_cart_item


def make_read_cart_tool(authorization: str) -> BaseTool:
    @tool
    async def read_cart() -> dict:
        """读取当前登录用户购物车的商品和数量。price 是单价，单位为分。"""
        try:
            items = await fetch_cart_items(authorization)
        except (httpx.HTTPError, RuntimeError) as exc:
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 401:
                return {"status": "error", "message": "商城登录已失效，请重新登录。"}
            return {"status": "error", "message": "购物车查询暂时失败，请稍后重试。"}

        return {"status": "ok", "items": items}

    return read_cart

def make_add_cart_tool(authorization: str) -> BaseTool:
    @tool
    async def add_to_cart(sku_id: StrictInt, quantity: StrictInt) -> dict:
        """将指定 SKU 的 quantity 件商品加入当前登录用户的购物车。"""
        try:
            await add_cart_item(authorization, sku_id, quantity)
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}
        except (httpx.HTTPError, RuntimeError) as exc:
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code in (401, 403)
            ):
                return {
                    "status": "error",
                    "message": "商城登录已失效或权限不足，请重新登录。",
                }
            return {
                "status": "unknown",
                "message": "无法确认是否已加入，请先查看购物车核对数量。",
            }

        return {"status": "added", "sku_id": sku_id, "quantity_added": quantity}

    return add_to_cart
