import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

logger = logging.getLogger(__name__)
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MAX_TOOL_ROUNDS = 5

Json = dict[str, object]


class AIUnavailableError(Exception):
    pass


class DailyCap:
    """Counts calls in memory, so the real limit is this times the number of instances."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._day: date | None = None
        self._used = 0

    def spend(self) -> None:
        today = datetime.now(UTC).date()
        if today != self._day:
            self._day, self._used = today, 0
        if self._used >= self._limit:
            raise AIUnavailableError("Today's AI limit is used up.")
        self._used += 1


@dataclass(frozen=True)
class Tool:
    description: str
    parameters: Json
    run: Callable[..., object]


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    invalid_answers: int = 0


class GeminiClient:
    def __init__(
        self, http: httpx.AsyncClient, api_key: SecretStr, model: str, cap: DailyCap
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._cap = cap
        self.model = model

    async def send(self, body: Json, usage: Usage) -> list[Json]:
        if not self._api_key.get_secret_value():
            raise AIUnavailableError("GEMINI_API_KEY is empty.")
        self._cap.spend()
        usage.calls += 1
        try:
            response = await self._http.post(
                URL,
                headers={"x-goog-api-key": self._api_key.get_secret_value()},
                json={"model": self.model, "store": False, **body},
            )
            response.raise_for_status()
            reply = response.json()
            tokens = reply.get("usage") or {}
            usage.input_tokens += tokens.get("total_input_tokens") or 0
            usage.output_tokens += (tokens.get("total_output_tokens") or 0) + (
                tokens.get("total_thought_tokens") or 0
            )
            return list(reply["steps"])
        except httpx.HTTPStatusError as error:
            raise AIUnavailableError(f"Gemini returned {error.response.status_code}.") from error
        except (httpx.HTTPError, ValueError, KeyError) as error:
            raise AIUnavailableError("Gemini isn't responding right now.") from error


@dataclass
class Conversation[Answer: BaseModel]:
    """Keeps the history here, because requests are sent with storage turned off."""

    client: GeminiClient
    instructions: str
    answer_type: type[Answer]
    schema: Json
    tools: Mapping[str, Tool] = field(default_factory=dict)
    retries: int = 1
    usage: Usage = field(default_factory=Usage)
    history: list[Json] = field(default_factory=list)

    async def ask(self, text: str) -> Answer:
        self._say(text)
        while True:
            reply = await self._reply()
            try:
                return self.answer_type.model_validate_json(reply)
            except ValidationError as error:
                self.usage.invalid_answers += 1
                if not self.retries:
                    raise AIUnavailableError("Gemini sent an unusable answer.") from error
                self.retries -= 1
                problems = [
                    f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors()
                ]
                self._say("That answer was invalid. Fix it: " + "; ".join(problems[:10]))

    def _say(self, text: str) -> None:
        self.history.append({"type": "user_input", "content": [{"type": "text", "text": text}]})

    async def _reply(self) -> str:
        for rounds_left in reversed(range(MAX_TOOL_ROUNDS)):
            body = self._body(with_tools=rounds_left > 0)
            steps = await self.client.send(body, self.usage)
            self.history += steps
            tool_calls = [step for step in steps if step.get("type") == "function_call"]
            if not tool_calls:
                return "".join(
                    part.get("text", "")
                    for step in steps
                    if step.get("type") == "model_output"
                    for part in step.get("content") or []
                )
            self.history += [self._run_tool(call) for call in tool_calls]
        raise AIUnavailableError("Gemini never finished its answer.")

    def _body(self, *, with_tools: bool) -> Json:
        body: Json = {
            "system_instruction": self.instructions,
            "input": self.history,
            "generation_config": {"thinking_level": "low"},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": self.schema,
            },
        }
        if self.tools and with_tools:
            body["tools"] = [
                {
                    "type": "function",
                    "name": name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
                for name, tool in self.tools.items()
            ]
        return body

    def _run_tool(self, call: Json) -> Json:
        name = str(call.get("name"))
        try:
            result = self.tools[name].run(**(call.get("arguments") or {}))
        except (KeyError, TypeError, ValueError):
            result = {"error": "Unknown tool or wrong arguments."}
        return {
            "type": "function_result",
            "name": name,
            "call_id": call.get("id"),
            "result": [{"type": "text", "text": json.dumps(result)}],
        }
