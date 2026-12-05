import json
from collections.abc import Iterable, Iterator
from getpass import getpass
from uuid import uuid4

import httpx


CHAT_PATH = "/api/agent/chat"


def iter_sse_events(lines: Iterable[str]) -> Iterator[tuple[str, dict]]:
    event_type = "message"
    data_lines: list[str] = []

    for line in lines:
        if not line:
            if data_lines:
                data = json.loads("\n".join(data_lines))
                if not isinstance(data, dict):
                    raise RuntimeError("服务端事件数据格式有误。")
                yield event_type, data
            event_type = "message"
            data_lines.clear()
        elif line.startswith("event:"):
            event_type = line[6:].removeprefix(" ")
        elif line.startswith("data:"):
            data_lines.append(line[5:].removeprefix(" "))


def stream_reply(client: httpx.Client, path: str, body: dict) -> dict | None:
    pending = None

    with client.stream("POST", path, json=body) as response:
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").startswith("text/event-stream"):
            raise RuntimeError("服务端没有返回 SSE 事件流。")

        for event_type, data in iter_sse_events(response.iter_lines()):
            if event_type == "token":
                print(data["content"], end="", flush=True)
            elif event_type == "approval_required" and pending is None:
                pending = data
            elif event_type == "error":
                raise RuntimeError(data["message"])
            elif event_type == "done":
                if data["thread_id"] != body["thread_id"]:
                    raise RuntimeError("返回的会话 ID 不匹配。")
                if data["interrupted"] != (pending is not None):
                    raise RuntimeError("返回的审批状态不完整。")
                print()
                return pending
            elif event_type == "progress":
                print(f"\n[{data['message']}]", flush=True)

    raise RuntimeError("连接在收到 done 前结束。")


def ask_decision(pending: dict) -> str:
    actions = pending["action_requests"]
    for action in actions:
        print(f"待确认：{action['name']}")
        print(json.dumps(action["args"], ensure_ascii=False, indent=2))

    choices = {"n": "reject"}
    if len(actions) == 1:
        choices["y"] = "approve"
        prompt = "批准输入 y，拒绝输入 n："
    else:
        prompt = "这批操作只能整批拒绝，输入 n："

    while True:
        answer = input(prompt).strip().lower()
        if answer in choices:
            return choices[answer]


def main() -> None:
    token = getpass("商城登录 token（留空匿名聊天）：").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    thread_id = str(uuid4())

    with httpx.Client(
        base_url="http://127.0.0.1:9000",
        headers=headers,
        timeout=90.0,
        trust_env=False,
    ) as client:
        print("输入 /exit 退出。")
        while True:
            message = input("\n你> ").strip()
            if message == "/exit":
                return
            if not message:
                continue

            try:
                pending = stream_reply(
                    client, CHAT_PATH, {"message": message, "thread_id": thread_id}
                )
                while pending is not None:
                    decision = ask_decision(pending)
                    pending = stream_reply(
                        client,
                        f"{CHAT_PATH}/approval",
                        {
                            "thread_id": thread_id,
                            "interrupt_id": pending["interrupt_id"],
                            "decision": decision,
                        },
                    )
            except httpx.HTTPStatusError as exc:
                print(f"\n请求失败，HTTP {exc.response.status_code}。")
            except httpx.RequestError:
                print("\n连接聊天服务失败。")
            except (RuntimeError, ValueError) as exc:
                print(f"\n请求未完成：{exc}")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n已退出。")