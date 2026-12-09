import os

from google.adk.agents.llm_agent import Agent

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _model_name() -> str:
    configured = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip()
    return configured or DEFAULT_MODEL


root_agent = Agent(
    model=_model_name(),
    name="asistente",
    description="Responde preguntas en español.",
    instruction=(
        "Eres un asistente breve y claro. "
        "Respondes en español. "
        "Si no sabes algo, lo dices."
    ),
)
