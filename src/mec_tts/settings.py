# Configurações do módulo mec_tts (paths, retries, formatos)

import os
from dataclasses import dataclass
from pathlib import Path

from mec_core.paths import resolve_path

# Pasta raiz do repositório (…/mec-idiomas-media)
BASE_DIR = Path(__file__).resolve().parents[2]


def get_mec_env() -> str:
    env = os.getenv("MEC_ENV", "DEV").strip().upper()
    if env not in {"DEV", "STAGING", "PROD"}:
        raise ValueError(f"MEC_ENV inválido: {env}. Use DEV, STAGING ou PROD.")
    return env


MEC_ENV = get_mec_env()
ENV_LOWER = MEC_ENV.lower()


@dataclass
class Config:
    # Planilha de entrada do TTS
    input_excel: Path = resolve_path(BASE_DIR, "input/tts/mec_idiomas_audio_input.xlsx")

    # Nome da aba de entrada
    input_sheet: str = "INPUT"

    # Arquivos de configuração do TTS
    recipes_json: Path = resolve_path(BASE_DIR, "config/tts/recipes.json")
    ssml_templates_json: Path = resolve_path(BASE_DIR, "config/tts/ssml_templates.json")

    # Credenciais do Google TTS (service account)
    google_credentials: Path = resolve_path(BASE_DIR, "keys/google/credentials.json")

    # Saídas do TTS (agora separadas por ambiente)
    out_audio_dir: Path = resolve_path(BASE_DIR, f"out/tts/audios/{ENV_LOWER}")
    out_reports_dir: Path = resolve_path(BASE_DIR, f"out/tts/reports/{ENV_LOWER}")

    # Parâmetros do relatório
    report_prefix: str = "mec_idiomas_audio_output"
    report_date_format: str = "%Y-%m-%d"

    # Retry em caso de falhas na síntese (opcional: variar por ambiente depois)
    max_retries: int = 2
    retry_backoff_sec: float = 0.8


# Instância global usada pelo módulo
CONFIG = Config()