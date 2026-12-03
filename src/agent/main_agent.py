from deepagents import create_deep_agent

from src.agent.config import create_chat_model


def create_mall_agent():
    return create_deep_agent(
        model=create_chat_model(),
        system_prompt=(
            "你是数码商城的购物助手，请用中文简洁回答。"
            "遇到需要实时查询商品、库存或订单的问题，"
            "如实说明目前无法查询。"
        ),
    )