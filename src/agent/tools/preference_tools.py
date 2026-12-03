from dataclasses import dataclass

from langchain.tools import ToolRuntime
from langchain_core.tools import tool


@dataclass(frozen=True)
class ShoppingContext:
    user_id: str


@tool
async def read_shopping_preferences(runtime: ToolRuntime[ShoppingContext]) -> dict:
    """读取当前用户已保存的购物预算和商品类别。"""
    if runtime.store is None or runtime.context is None:
        return {"status": "error", "message": "当前会话未配置购物偏好。"}

    namespace = ("users", runtime.context.user_id)
    item = await runtime.store.aget(namespace, "shopping_preferences")

    if item is None:
        return {"status": "not_found", "message": "尚未保存购物偏好。"}

    return {"status": "found", "preferences": item.value}