import argparse
import os

from mec_images.runner import run
from mec_core.logging import get_logger

log = get_logger("mec_images.cli")


# ------------------------------------------------------------------------------
# ENTRYPOINT (CLI)
# ------------------------------------------------------------------------------
# Este script é o ponto de entrada oficial do MEC Images.
# Ele interpreta:
#   • argumentos de linha de comando (--limit, --only-status)
#   • variáveis de ambiente (MEC_ENV, MEC_IMAGES_DRY_RUN)
#
# Toda a lógica pesada fica no runner.
# ------------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline de geração de imagens do MEC Idiomas"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Processa apenas as N primeiras linhas da planilha (modo debug)"
    )

    parser.add_argument(
        "--no-tqdm",
        action="store_true",
        help="Desativa a barra de progresso"
    )

    args = parser.parse_args()

    # --------------------------------------------------------------------------
    # CONTEXTO DE EXECUÇÃO (igual ao MEC_TTS)
    # --------------------------------------------------------------------------
    mec_env = os.getenv("MEC_ENV", "DEV").upper()
    dry_run = os.getenv("MEC_IMAGES_DRY_RUN", "true").lower() == "true"

    log.info("=== MEC IMAGES ===")
    log.info(f"Ambiente........: {mec_env}")
    log.info(f"Dry run.........: {dry_run}")
    log.info(f"Limit...........: {args.limit}")
    log.info("===================")

    # --------------------------------------------------------------------------
    # EXECUÇÃO DO PIPELINE
    # --------------------------------------------------------------------------
    report = run(
        use_tqdm=not args.no_tqdm,
        limit=args.limit
    )


    # --------------------------------------------------------------------------
    # OUTPUT FINAL
    # --------------------------------------------------------------------------
    print(f"Relatório gerado em: {report}")


if __name__ == "__main__":
    main()