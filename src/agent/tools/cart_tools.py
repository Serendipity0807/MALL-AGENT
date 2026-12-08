import httpx
from langchain_core.tools import BaseTool, tool

from src.integrations.mall_cart import fetch_cart_items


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