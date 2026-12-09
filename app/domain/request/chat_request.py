from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatRequest(BaseModel):
    """Cuerpo de POST /api/v1/chat."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    prompt: str
    session_id: str | None = Field(default=None, alias="sessionId")

    @field_validator("prompt")
    @classmethod
    def prompt_con_texto(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("El prompt es obligatorio")
        return text

    @field_validator("session_id", mode="before")
    @classmethod
    def session_vacia_es_nueva(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("sessionId debe ser texto")
        text = value.strip()
        return text or None
