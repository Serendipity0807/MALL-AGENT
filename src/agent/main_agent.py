from deepagents import create_deep_agent

from src.agent.config import create_chat_model
from src.agent.tools.product_tools import get_product_detail


def create_mall_agent():
    return create_deep_agent(
        model=create_chat_model(),
        system_prompt=(
            "你是数码商城的购物助手，请用中文简洁回答。"
            "用户提供商品 SPU ID 并询问详情时，调用 get_product_detail，并根据工具结果回答。"
            "区分商品未找到与查询失败。目前无法查询实时库存或订单，请如实说明。"
        ),
        tools=[get_product_detail],
    )
