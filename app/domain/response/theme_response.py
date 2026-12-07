from pydantic import BaseModel, ConfigDict, Field


class ThemeResponse(BaseModel):
    """Cuerpo de GET /api/v1/theme. Incluye todas las propiedades de la sección theme."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    base_color: str = Field(alias="baseColor", pattern=r"^#[0-9A-Fa-f]{6}$")
