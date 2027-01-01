import json
from collections.abc import Sequence

import httpx
from pydantic import SecretStr

from app.ai.client import DailyCap, GeminiClient


def says(answer: object) -> dict:
    text = answer if isinstance(answer, str) else json.dumps(answer)
    return {"steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}]}


def calls(name: str, **arguments: object) -> dict:
    call = {"type": "function_call", "id": "1", "name": name, "arguments": arguments}
    return {"steps": [{"type": "thought", "signature": "s"}, call]}


class FakeGemini:
    def __init__(self, replies: Sequence[dict | int], cap: int = 100) -> None:
        self.replies = list(replies)
        self.requests: list[dict] = []
        http = httpx.AsyncClient(transport=httpx.MockTransport(self._reply))
        self.client = GeminiClient(http, SecretStr("test-key"), "test-model", DailyCap(cap))

    def _reply(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        reply = self.replies.pop(0)
        return httpx.Response(reply) if isinstance(reply, int) else httpx.Response(200, json=reply)

    @property
    def sent(self) -> str:
        return json.dumps(self.requests)
