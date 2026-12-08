from pathlib import Path

from deepagents import FilesystemPermission, SubAgent, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.store.base import BaseStore

from src.agent.config import create_chat_model
from src.agent.tools.preference_tools import (
    ShoppingContext,
    read_shopping_preferences,
    save_shopping_preferences,
)
from src.agent.tools.product_tools import (
    compare_product_budget,
    get_product_detail,
    search_products,
)

SKILLS_DIR = Path(__file__).resolve().parent / "skills"

PRODUCT_COMPARISON_AGENT: SubAgent = {
    "name": "product-comparison",
    "description": "比较两件或更多商城商品的规格、当前价格或预算适配情况。",
    "system_prompt": (
        "你是商城商品对比助手。先读取 /skills/product-comparison/SKILL.md，再按技能调用工具。"
        "以委派里提供的商品、预算和比较目标为准。遇到名称歧义或缺少关键信息时，说明需要确认什么。"
        "向主 Agent 返回商品名、SPU ID、规格、当前价格和预算判断，标明金额单位。"
    ),
    "tools": [search_products, get_product_detail, compare_product_budget],
    "skills": ["/skills/"],
    "interrupt_on": {},
}

def create_mall_agent(
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
    allow_preference_saves: bool = True,
    read_cart_tool: BaseTool | None = None,
    add_cart_tool: BaseTool | None = None,
):
    tools = [get_product_detail, search_products, compare_product_budget]
    if read_cart_tool is not None:
        tools.append(read_cart_tool)
    interrupt_on = {}
    if store is not None:
        tools.append(read_shopping_preferences)
        if checkpointer is not None and allow_preference_saves:
            tools.append(save_shopping_preferences)
            interrupt_on["save_shopping_preferences"] = {
                "allowed_decisions": ["approve", "reject"],
            }

    if add_cart_tool is not None and checkpointer is not None:
        tools.append(add_cart_tool)
        interrupt_on[add_cart_tool.name] = {
            "allowed_decisions": ["approve", "reject"],
        }

    backend = CompositeBackend(
        default=StateBackend(),
        routes={
            "/skills/": FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
        },
    )

    return create_deep_agent(
        model=create_chat_model(),
        system_prompt=(
            "你是数码商城的购物助手，请用中文简洁回答，并根据工具结果作答。"
            "用户要求比较多件商品时，通过 task 委派给 product-comparison 子 Agent。"
            "委派时带上商品名称或 SPU ID、用户给出的预算和比较目标。收到结果后据实回答。"
            "其他商品查询中，用户只提供名称或型号时，先调用 search_products。"
            "有多个候选时，列出名称和 SPU ID，请用户指定。"
            "需要查询时，使用用户提供的 SPU ID 或唯一候选的 spu_id。"
            "要判断价格是否在预算内时，使用 compare_product_budget。"
            "预算工具接收非负整数元。预算缺失或不符合时，请用户确认。"
            "只询问详情或规格时，使用 get_product_detail。"
            "价格缺失时说明无法比较。"
            "区分商品未找到与查询失败。目前无法查询实时库存或订单。"
            "用户询问已保存的购物偏好时，若 read_shopping_preferences 可用，调用它并根据结果回答。"
            "用户明确要求保存预算和商品类别时，若保存工具可用，调用它。"
            "根据工具的实际结果说明是否保存，人工拒绝后结束本次保存。"
            "用户要求查看购物车时，若 read_cart 可用，调用它。需要登录时，请提示用户登录商城。"
            "用户要求加购时，若 add_to_cart 可用，先确认具体 SKU 和增加件数，再调用它。"
            "需要登录时，请提示用户登录商城。"
            "人工拒绝后结束本次加购。写入结果不确定时，提示用户查询购物车核对数量。"
        ),
        tools=tools,
        checkpointer=checkpointer,
        store=store,
        context_schema=ShoppingContext if store is not None else None,
        interrupt_on=interrupt_on or None,
        backend=backend,
        subagents=[PRODUCT_COMPARISON_AGENT],
        permissions=[
            FilesystemPermission(
                operations=["write"],
                paths=["/skills", "/skills/**"],
                mode="deny",
            ),
        ],
    )
