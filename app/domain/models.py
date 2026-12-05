from pydantic import BaseModel, ConfigDict, Field


class Theme(BaseModel):
    """Fragmento tipado del feature JSON `theme` de GrowthBook."""

    model_config = ConfigDict(populate_by_name=True)

    base_color: str = Field(alias="baseColor", pattern=r"^#[0-9A-Fa-f]{6}$")


class AppFeatures(BaseModel):
    """Snapshot completo de flags que el servicio guarda en caché."""

    model_config = ConfigDict(populate_by_name=True)

    theme: Theme
