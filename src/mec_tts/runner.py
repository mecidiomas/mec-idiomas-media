# Orquestra o pipeline: prepara pastas, carrega configs, lê planilha, gera áudios e escreve relatório

import os
from time import perf_counter
import pandas as pd

from mec_core.utils import ensure_dirs
from mec_core.logging import get_logger

from .settings import CONFIG
from .config_loader import load_json
from .io_excel import read_input_excel
from .google_client import get_google_client
from .reporting import build_report_path, write_report
from .tts_engine import synthesize_one


log = get_logger("mec_tts")

def _truthy_env(var_name: str, default: str = "false") -> bool:
    return str(os.getenv(var_name, default)).strip().lower() in {"1", "true", "yes", "y", "sim", "s"}


def run(
    use_tqdm: bool = True,
    limit: int | None = None,
    only_status: str | None = None,
) -> str:
    # Garante que todas as pastas necessárias existam antes da execução
    ensure_dirs(
        CONFIG.input_excel.parent,
        CONFIG.out_audio_dir,
        CONFIG.out_reports_dir,
        CONFIG.recipes_json.parent,
        CONFIG.ssml_templates_json.parent,
        CONFIG.google_credentials.parent,
    )

    # Carrega as configurações de receitas e templates SSML
    recipes_cfg = load_json(CONFIG.recipes_json)
    ssml_cfg = load_json(CONFIG.ssml_templates_json)

    # Lê a planilha de entrada
    df = read_input_excel()

    # Filtra por Status (opcional). Mantém compatibilidade caso a planilha ainda não tenha a coluna.
    if only_status:
        if "Status" in df.columns:
            df = df[df["Status"].astype(str).str.upper().eq(str(only_status).upper())]
        else:
            log.warning(
                "Filtro only_status ignorado: a planilha de input não possui a coluna 'Status'."
            )

    # Limite de linhas para smoke tests/local debugging
    if limit is not None:
        df = df.head(limit)
    total_rows = len(df)

    # Define o caminho do relatório desta execução
    report_path = build_report_path()

    # DRY RUN global (mec_tts): MEC_TTS_DRY_RUN=true NÃO chama API
    if _truthy_env("MEC_TTS_DRY_RUN", default="false"):
        log.warning("MEC_TTS_DRY_RUN ativo: NÃO serão feitas chamadas à API (0 custo).")

    # Inicializa o cliente Google TTS
    client = get_google_client()

    # Inicia a contagem de tempo
    t0 = perf_counter()
    results = []

    # Prepara o iterador sobre as linhas da planilha
    iterator = df.to_dict(orient="records")

    # Usa barra de progresso se habilitado
    if use_tqdm:
        from tqdm import tqdm
        iterator = tqdm(iterator, total=total_rows, desc="Gerando áudios")

    ok = err = skip = 0

    # Processa cada linha da planilha
    for row in iterator:
        res = synthesize_one(client, row, recipes_cfg, ssml_cfg)
        results.append(res)

        if res["Status"] == "SUCCESS":
            ok += 1
        elif res["Status"] == "ERROR":
            err += 1
        else:
            skip += 1

        # Log simples quando não estiver usando tqdm
        if not use_tqdm:
            log.info(f"[{ok+err+skip}/{total_rows}] {res['ScreenCode']} -> {res['Status']}")

    # Converte os resultados em DataFrame e escreve o relatório
    df_out = pd.DataFrame(results)
    write_report(report_path, df_out)

    elapsed = perf_counter() - t0
    log.info(f"=== Fim === OK={ok} ERR={err} SKIP={skip} | Tempo total: {elapsed:0.1f}s")

    # Retorna o caminho absoluto do relatório gerado
    return str(report_path.resolve())