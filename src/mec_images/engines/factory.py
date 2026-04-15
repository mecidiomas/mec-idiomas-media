from .openai_engine import OpenAIImageEngine


def get_engine(provider: str):
    """
    Factory de engines (plugável).

    Regra:
      - provider vem da planilha (coluna Provider) ou do default em settings.py.
      - Retorna uma instância do engine correspondente.
    """
    p = (provider or "").strip().lower()

    if p == "openai":
        return OpenAIImageEngine()

    # Deixa explícito para facilitar onboarding e debug
    raise ValueError(f"Provider não suportado ainda: {provider}")