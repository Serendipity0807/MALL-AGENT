from deepagents import create_deep_agent
from langgraph.checkpoint.base import BaseCheckpointSaver

from src.agent.config import create_chat_model
from src.agent.tools.product_tools import (
    compare_product_budget,
    get_product_detail,
    search_products,
)


def create_mall_agent(*, checkpointer: BaseCheckpointSaver | None = None):
    return create_deep_agent(
        model=create_chat_model(),
        system_prompt=(
            "你是数码商城的购物助手，请用中文简洁回答，并根据工具结果作答。"
            "用户询问商品且只提供名称或型号时，先调用 search_products。"
            "有多个候选时，列出名称和 SPU ID，请用户指定。"
            "需要查询时，使用用户提供的 SPU ID 或唯一候选的 spu_id。"
            "要判断价格是否在预算内时，使用 compare_product_budget。"
            "预算工具接收非负整数元。预算缺失或不符合时，请用户确认。"
            "只询问详情或规格时，使用 get_product_detail。"
            "价格缺失时说明无法比较。"
            "区分商品未找到与查询失败。目前无法查询实时库存或订单。"
        ),
        tools=[get_product_detail, search_products, compare_product_budget],
        checkpointer=checkpointer,
    )