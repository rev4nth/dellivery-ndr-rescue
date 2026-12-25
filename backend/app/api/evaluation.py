"""Official evaluation hooks. Paths, fields and shapes are a fixed contract: do not change."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services import evaluation

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


class StartRequest(BaseModel):
    awb: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    tms_api_key: str = Field(min_length=1, repr=False)


class CustomerText(BaseModel):
    text: str = Field(max_length=4000)


class AgentText(BaseModel):
    text: str


class StartResponse(BaseModel):
    conversation_id: str
    messages: list[AgentText]


class TurnResponse(BaseModel):
    messages: list[AgentText]


@router.post("/conversations", response_model=StartResponse)
async def start_conversation(body: StartRequest) -> StartResponse:
    conversation_id, texts = await evaluation.start(body.awb, body.tms_api_key)
    return StartResponse(
        conversation_id=conversation_id, messages=[AgentText(text=text) for text in texts]
    )


@router.post("/conversations/{conversation_id}/messages", response_model=TurnResponse)
async def send_message(conversation_id: str, body: CustomerText) -> TurnResponse:
    texts = await evaluation.deliver(conversation_id, body.text)
    return TurnResponse(messages=[AgentText(text=text) for text in texts])
