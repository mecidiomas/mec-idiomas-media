"""CLI oficial do MEC TTS (áudios).

Execução típica (PowerShell):
  $env:PYTHONPATH="src"; python scripts/generate_tts_mec_idiomas.py --limit 20 --only-status TODO

Este script espelha o padrão do `scripts/generate_images_mec_idiomas.py`:
  - argumentos de linha de comando (limit, only-status, no-tqdm)
  - variáveis de ambiente (MEC_ENV, MEC_TTS_DRY_RUN)
  - cabeçalho informativo no terminal (logs)
"""

import argparse
import os

from dotenv import load_dotenv

from mec_core.logging import get_logger
from mec_tts.runner import run


log = get_logger("mec_tts.cli")


def main() -> None:
    load_dotenv()  # carrega .env para os.environ

    parser = argparse.ArgumentParser(
        description="Pipeline de geração de áudios (TTS) do MEC Idiomas"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Processa apenas as N primeiras linhas da planilha (modo debug)",
    )

    parser.add_argument(
        "--only-status",
        type=str,
        default=None,
        help=(
            "Filtra linhas pelo status (ex: TODO, ERROR, SKIPPED). "
            "Só tem efeito se a planilha de input possuir a coluna 'Status'."
        ),
    )

    parser.add_argument(
        "--no-tqdm",
        action="store_true",
        help="Desativa a barra de progresso",
    )

    args = parser.parse_args()

    # --------------------------------------------------------------------------
    # CONTEXTO DE EXECUÇÃO (padrão MEC)
    # --------------------------------------------------------------------------
    mec_env = os.getenv("MEC_ENV", "DEV").upper()
    dry_run = os.getenv("MEC_TTS_DRY_RUN", "false").strip().lower() in {"1", "true", "yes", "y", "sim", "s"}

    log.info("=== MEC TTS ===")
    log.info(f"Ambiente........: {mec_env}")
    log.info(f"Dry run.........: {dry_run}")
    log.info(f"Limit...........: {args.limit}")
    log.info(f"Only status.....: {args.only_status}")
    log.info("===============")

    report = run(
        use_tqdm=not args.no_tqdm,
        limit=args.limit,
        only_status=args.only_status,
    )

    print(f"Relatório gerado em: {report}")


if __name__ == "__main__":
    main()
