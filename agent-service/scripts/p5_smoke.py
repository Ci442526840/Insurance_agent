"""P5 在线冒烟测试：默认针对 http://127.0.0.1:8001。

用法：
    python scripts/p5_smoke.py
    P5_BASE_URL=http://example.com P5_USER_ID=1 python scripts/p5_smoke.py
"""

import asyncio
import json
import os

import httpx

BASE_URL = os.getenv("P5_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
USER_ID = int(os.getenv("P5_USER_ID", "1"))
POLICY_ID = os.getenv("P5_POLICY_ID", "10000000-0000-0000-0000-000000000001")
CLAIM_NUMBER = os.getenv("P5_CLAIM_NUMBER", "CLM-DEMO-2026-0001")


def decode_sse(data: str):
    try:
        value = json.loads(data)
    except ValueError:
        return data
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


async def chat(client: httpx.AsyncClient, thread_id: str, text: str):
    events = []
    event_name = None
    data_lines = []
    async with client.stream(
        "POST",
        "/api/v1/chat",
        json={"thread_id": thread_id, "message": text},
    ) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            if line == "":
                if event_name is not None:
                    events.append((event_name, "\n".join(data_lines)))
                event_name = None
                data_lines = []
            elif line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
    if event_name is not None:
        events.append((event_name, "\n".join(data_lines)))

    message = "".join(decode_sse(data) for name, data in events if name == "message")
    extras = [json.loads(decode_sse(data)) for name, data in events if name == "additional_info"]
    done = [json.loads(decode_sse(data)) for name, data in events if name == "done"]
    assert done and done[-1]["finish_reason"] == "stop", f"SSE 未正常结束: {text}"
    return message, extras


async def main() -> None:
    headers = {"x-user-id": str(USER_ID)}
    async with httpx.AsyncClient(base_url=BASE_URL, headers=headers, timeout=180) as client:
        assert (await client.get("/health")).status_code == 200
        print("PASS 健康检查")

        async with httpx.AsyncClient(base_url=BASE_URL, timeout=30) as anon:
            assert (await anon.get("/api/v1/policies")).status_code == 401
            assert (await anon.get(
                "/api/v1/policies",
                headers={"Authorization": "Bearer invalid"},
            )).status_code == 401
        print("PASS 未认证与无效 JWT 401")

        async with httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"x-user-id": str(USER_ID + 100000)},
            timeout=30,
        ) as other:
            assert (await other.get(
                f"/api/v1/claims/by-number/{CLAIM_NUMBER}"
            )).status_code == 404
        print("PASS 跨用户理赔查询 404")

        policies = await client.get("/api/v1/policies")
        assert policies.status_code == 200 and policies.json()["items"]
        print("PASS 保单列表")

        detail = await client.get(f"/api/v1/policies/{POLICY_ID}")
        assert detail.status_code == 200 and detail.json()["policy_number"]
        print("PASS 保单详情")

        claim = await client.get(f"/api/v1/claims/by-number/{CLAIM_NUMBER}")
        assert claim.status_code == 200 and claim.json()["status_message"]
        print("PASS 理赔进度与状态说明")

        guide = await client.get(f"/api/v1/claim-guides/{POLICY_ID}")
        assert guide.status_code == 200 and guide.json()["sources"]
        print("PASS 理赔指引与条款引用")

        thread = await client.post("/api/v1/chat-threads", json={"title": "P5 自动验收"})
        thread_id = thread.json()["id"]
        try:
            message, extras = await chat(client, thread_id, "我有哪些保单")
            assert "POL-" in message and message.count("POL-DEMO-2026-0001") == 1
            assert extras and "policies" in extras[-1]
            print("PASS SSE 保单查询与卡片")

            message, _ = await chat(client, thread_id, f"{CLAIM_NUMBER} 审核到哪了")
            assert "reviewing" in message and "住院医疗费用理赔材料审核中" in message
            print("PASS SSE 理赔进度")

            message, extras = await chat(client, thread_id, "这张保单怎么理赔")
            assert "理赔" in message and extras
            assert "policies" in extras[-1] and "clause_sources" in extras[-1]
            print("PASS SSE 多轮理赔指引与双卡片")

            message, extras = await chat(client, thread_id, "我要投诉")
            assert "人工服务" in message and extras and "handoff" in extras[-1]
            print("PASS SSE 转人工卡片")

            for _ in range(3):
                message, extras = await chat(client, thread_id, "那个东西怎么样")
            assert "人工服务" in message and extras and "handoff" in extras[-1]
            print("PASS 连续 3 次兜底升级")

            history = await client.get(f"/api/v1/chat-threads/{thread_id}/messages")
            payload = history.json()
            assert len(payload["messages"]) >= 10
            assert "handoff" in (payload["messages"][-1].get("additional_info") or {})
            print("PASS 历史恢复")
        finally:
            await client.delete(f"/api/v1/chat-threads/{thread_id}")

    print("P5 SMOKE PASS")


if __name__ == "__main__":
    asyncio.run(main())
