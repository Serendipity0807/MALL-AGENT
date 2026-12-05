from pathlib import Path

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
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

def create_mall_agent(
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
    allow_preference_saves: bool = True,
):
    tools = [get_product_detail, search_products, compare_product_budget]
    interrupt_on = None
    if store is not None:
        tools.append(read_shopping_preferences)
        if checkpointer is not None and allow_preference_saves:
            tools.append(save_shopping_preferences)
            interrupt_on = {
                "save_shopping_preferences": {
                    "allowed_decisions": ["approve", "reject"],
                },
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
            "用户要求比较多件商品时，先读取 product-comparison 技能，再按技能调用工具。"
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
        ),
        tools=tools,
        checkpointer=checkpointer,
        store=store,
        context_schema=ShoppingContext if store is not None else None,
        interrupt_on=interrupt_on,
        backend=backend,
        skills=["/skills/"],
        permissions=[
            FilesystemPermission(
                operations=["write"],
                paths=["/skills", "/skills/**"],
                mode="deny",
            ),
        ],
    )
