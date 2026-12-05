import httpx


async def fetch_current_user_id(
    authorization: str,
    base_url: str = "http://127.0.0.1:8080",
) -> str:
    """通过商城网关验证登录身份并返回用户 ID。"""
    async with httpx.AsyncClient(
        base_url=base_url, timeout=5.0, trust_env=False,
    ) as client:
        response = await client.get(
            "/api/v1/user/me",
            headers={"Authorization": authorization},
        )
        response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("用户身份接口返回了无效 JSON。") from exc

    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise RuntimeError("用户身份接口返回异常。")

    data = payload.get("data")
    user_id = data.get("userId") if isinstance(data, dict) else None
    if type(user_id) is not int or user_id <= 0:
        raise RuntimeError("用户身份响应缺少有效的 userId。")

    return str(user_id)