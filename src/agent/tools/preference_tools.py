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

@tool
async def save_shopping_preferences(
    budget_yuan: int,
    category: str,
    runtime: ToolRuntime[ShoppingContext],
) -> dict:
    """保存当前用户的购物预算（整数元）和商品类别。"""
    if runtime.store is None or runtime.context is None:
        return {"status": "error", "message": "当前会话未配置购物偏好。"}

    category = category.strip()
    if budget_yuan < 0 or not category:
        return {"status": "error", "message": "请提供非负整数元预算和商品类别。"}

    preferences = {"budget_yuan": budget_yuan, "category": category}
    namespace = ("users", runtime.context.user_id)
    await runtime.store.aput(namespace, "shopping_preferences", preferences)

    return {"status": "saved", "preferences": preferences}