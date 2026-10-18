"""Optional n8n orchestration of the storefront assistant.

n8n only moves data: it receives a signed turn state, asks the backend step endpoint what
to do next, forwards the backend-built request to Ollama and returns the signed result.
The backend loads the store, history, catalog and orders itself, validates every model
output and persists the reply, so n8n cannot choose a store or authorize an operation.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Engine
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from dukaan_api.assistant import (
    Answer,
    AssistantFailure,
    Final,
    ModelStep,
    Retrieval,
    after_plan,
    begin,
    chat_request,
    finish,
    parse_reply,
    plan_schema,
    recent_history,
)
from dukaan_api.config import Settings
from dukaan_api.delivery import NoRedirect
from dukaan_api.models import WebTurn
from dukaan_api.orders import Limiter

TOKEN_TTL = 600
TOKEN_LIMIT = 32768
OLLAMA_RESPONSE_LIMIT = 65536


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(key: str, data: dict[str, Any]) -> str:
    body = _b64(json.dumps(data, separators=(",", ":"), sort_keys=True).encode())
    mac = _b64(hmac.new(key.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{mac}"


def verify(key: str, token: object, kind: str) -> dict[str, Any]:
    if not isinstance(token, str) or len(token) > TOKEN_LIMIT or token.count(".") != 1:
        raise HTTPException(401, "N8N_STATE_INVALID")
    body, mac = token.split(".")
    expected = _b64(hmac.new(key.encode(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(mac, expected):
        raise HTTPException(401, "N8N_STATE_INVALID")
    try:
        data = json.loads(_unb64(body))
    except ValueError:
        raise HTTPException(401, "N8N_STATE_INVALID") from None
    if not isinstance(data, dict) or data.get("kind") != kind:
        raise HTTPException(401, "N8N_STATE_INVALID")
    if not isinstance(data.get("exp"), int) or data["exp"] < time.time():
        raise HTTPException(401, "N8N_STATE_EXPIRED")
    return data


class StepInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: str = Field(max_length=TOKEN_LIMIT)
    ollama_response: dict[str, Any] | None = None


class StepOutput(BaseModel):
    done: bool
    state: str | None = None
    ollama: dict[str, Any] | None = None
    result: str | None = None


def step_router(
    config: Settings, engine: Engine, limiter: Limiter, retrieval: Retrieval | None
) -> APIRouter:
    routes = APIRouter(prefix="/api/assistant/n8n")
    key = config.n8n_tool_key.get_secret_value()

    def result(state: dict[str, Any], **outcome: Any) -> StepOutput:
        token = sign(
            key, {"kind": "result", "turn": state["turn"], "exp": int(time.time()) + 60, **outcome}
        )
        return StepOutput(done=True, result=token)

    def proceed(state: dict[str, Any], step: Final | ModelStep) -> StepOutput:
        if isinstance(step, Final):
            return result(state, reply=step.reply, evidence=step.evidence, handover=step.handover)
        ollama = chat_request(config.ollama_model, step.messages, step.schema)
        following = {
            **state,
            "stage": step.stage,
            "candidates": step.candidates,
            "evidence": step.evidence,
            "exp": int(time.time()) + TOKEN_TTL,
        }
        return StepOutput(done=False, ollama=ollama, state=sign(key, following))

    @routes.post("/step", response_model=StepOutput)
    def step(payload: StepInput):
        state = verify(key, payload.state, "state")
        with Session(engine) as db:
            turn = db.get(WebTurn, state.get("turn"))
            if (
                turn is None
                or turn.state != "processing"
                or turn.store_id != state.get("store")
                or turn.conversation_id != state.get("conversation")
            ):
                raise HTTPException(409, "N8N_TURN_NOT_PROCESSING")
            store_id, conversation_id = turn.store_id, turn.conversation_id
            history = recent_history(db, conversation_id, store_id)
            stage = state.get("stage")
            try:
                if stage == "begin":
                    if payload.ollama_response is not None:
                        raise HTTPException(422, "N8N_STEP_INVALID")
                    return proceed(
                        state, begin(db, store_id, history, limiter, state["client"], retrieval)
                    )
                if payload.ollama_response is None:
                    raise HTTPException(422, "N8N_STEP_INVALID")
                if len(json.dumps(payload.ollama_response)) > OLLAMA_RESPONSE_LIMIT:
                    raise AssistantFailure("MODEL_RESPONSE_TOO_LARGE")
                if stage == "plan":
                    candidates = state["candidates"]
                    plan = parse_reply(payload.ollama_response, plan_schema(candidates))
                    return proceed(
                        state,
                        after_plan(
                            db, store_id, history, plan, candidates, limiter, state["client"]
                        ),
                    )
                if stage == "answer":
                    answer = parse_reply(payload.ollama_response, Answer)
                    return proceed(state, finish(answer, state["evidence"]))
            except AssistantFailure as exc:
                return result(state, error=exc.code)
            raise HTTPException(422, "N8N_STEP_INVALID")

    return routes


class N8nEngine:
    """Backend side: start the n8n workflow for one turn and verify its signed result."""

    def __init__(self, config: Settings):
        self.config = config
        self.key = config.n8n_tool_key.get_secret_value()
        self.opener = build_opener(NoRedirect)

    def call(self, state: str) -> object:
        request = Request(
            self.config.n8n_assistant_url,
            data=json.dumps({"state": state}).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Dukaan-Assistant-Key": self.config.n8n_assistant_secret.get_secret_value(),
            },
            method="POST",
        )
        # Two model calls plus orchestration overhead.
        timeout = 2 * self.config.chat_model_timeout + 30
        try:
            with self.opener.open(request, timeout=timeout) as response:
                raw = response.read(TOKEN_LIMIT + 1024)
        except HTTPError as exc:
            exc.close()
            raise AssistantFailure("N8N_HTTP_ERROR") from None
        except (URLError, TimeoutError, ConnectionError, OSError):
            raise AssistantFailure("N8N_UNAVAILABLE") from None
        try:
            return json.loads(raw).get("result")
        except (ValueError, AttributeError):
            raise AssistantFailure("N8N_RESPONSE_INVALID") from None

    def run(
        self, turn_id: str, store_id: str, conversation_id: str, client_key: str
    ) -> tuple[str, list[dict[str, str]], bool]:
        state = sign(
            self.key,
            {
                "kind": "state",
                "stage": "begin",
                "turn": turn_id,
                "store": store_id,
                "conversation": conversation_id,
                "client": client_key,
                "exp": int(time.time()) + TOKEN_TTL,
            },
        )
        token = self.call(state)
        try:
            outcome = verify(self.key, token, "result")
        except HTTPException:
            raise AssistantFailure("N8N_RESPONSE_INVALID") from None
        if outcome.get("turn") != turn_id:
            raise AssistantFailure("N8N_RESPONSE_INVALID")
        if "error" in outcome:
            raise AssistantFailure(str(outcome["error"])[:60])
        return outcome["reply"], outcome["evidence"], bool(outcome["handover"])
