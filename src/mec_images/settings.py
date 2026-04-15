import os
from dataclasses import dataclass
from pathlib import Path

from mec_core.paths import resolve_path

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
    # INPUTS
    input_excel: Path = resolve_path(BASE_DIR, "input/images/mec_idiomas_images_input.xlsx")
    input_sheet: str = "INPUT"

    # PROMPTS / ESTILOS
    base_prompt_txt: Path = resolve_path(BASE_DIR, "config/images/base_prompt.txt")
    negative_prompt_txt: Path = resolve_path(BASE_DIR, "config/images/negative_prompt.txt")
    styles_json: Path = resolve_path(BASE_DIR, "config/images/styles.json")

    # OUTPUTS
    out_images_dir: Path = resolve_path(BASE_DIR, f"out/images/assets/{ENV_LOWER}")
    out_reports_dir: Path = resolve_path(BASE_DIR, f"out/images/reports/{ENV_LOWER}")
    report_prefix: str = "mec_idiomas_images_output"
    report_date_format: str = "%Y-%m-%d"

    # DEFAULTS
    default_provider: str = "openai"
    default_model: str = "gpt-image-1"
    default_size: str = "1024x1536"
    default_output_format: str = "png"

    # SUPPORTED VALUES (por provider)
    supported_sizes: dict | None = None

    # RETRIES
    max_retries: int = 1
    retry_backoff_sec: float = 0.8

    def __post_init__(self) -> None:
        if self.supported_sizes is None:
            self.supported_sizes = {
                "openai": {"1024x1024", "1024x1536", "1536x1024", "auto"}
            }

        p = (self.default_provider or "").strip().lower()
        s = (self.default_size or "").strip().lower()

        allowed = self.supported_sizes.get(p)
        if allowed and s not in {x.lower() for x in allowed}:
            allowed_str = ", ".join(sorted({x.lower() for x in allowed}))
            raise ValueError(
                f"Config inválida: default_size='{self.default_size}' não é suportado "
                f"para provider '{self.default_provider}'. Valores suportados: {allowed_str}."
            )

CONFIG = Config()
