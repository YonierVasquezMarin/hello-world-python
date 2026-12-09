from pydantic import BaseModel, ConfigDict, Field


class ChatResponse(BaseModel):
    """Cuerpo de la respuesta de POST /api/v1/chat."""

    model_config = ConfigDict(populate_by_name=True)

    reply: str
    session_id: str = Field(alias="sessionId")
