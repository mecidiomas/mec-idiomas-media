from __future__ import annotations

import os
from time import perf_counter
from pathlib import Path

import pandas as pd

from mec_core.utils import ensure_dirs
from mec_core.logging import get_logger

from .settings import CONFIG
from .io_excel import read_input_excel
from .prompting import load_text, build_prompt
from .engines.base import ImageRequest
from .engines.factory import get_engine
from .reporting import build_report_path, write_report


# ==============================================================================
# LOGGER
# ==============================================================================
log = get_logger("mec_images")


# ==============================================================================
# HELPERS (parsers)
# ==============================================================================
def _truthy(value) -> bool:
    """
    Converte valores típicos de planilha em booleano.

    Aceita (case-insensitive):
      - YES/NO, TRUE/FALSE, 1/0, SIM/NÃO, Y/N, S/N
    """
    return str(value or "").strip().upper() in {"1", "TRUE", "YES", "Y", "SIM", "S"}


def _normalize_size(size: str) -> str:
    """Normaliza entrada do Size (planilha) para comparação."""
    return (size or "").strip().lower()


def _env_truthy(var_name: str, default: str = "false") -> bool:
    """
    Lê uma variável de ambiente e interpreta como booleano (padrão mec_tts).
    """
    return str(os.getenv(var_name, default)).strip().lower() in {"1", "true", "yes", "y", "sim", "s"}


def _is_dry_run() -> bool:
    """
    DRY RUN (padrão mec_tts):
    - MEC_IMAGES_DRY_RUN=true  -> NÃO chama API (0 custo)
    """
    if _env_truthy("MEC_IMAGES_DRY_RUN", default="false"):
        return True
    return False


# ==============================================================================
# FAIL-FAST: validações antes de chamar API
# ==============================================================================
def _validate_size(provider: str, size: str) -> tuple[bool, str]:
    """
    Valida o campo Size antes de chamar o engine.

    Regra:
      - Se Size estiver vazio -> OK (engine usará CONFIG.default_size).
      - Se provider tiver catálogo em CONFIG.supported_sizes -> valida contra ele.
      - Se inválido -> retorna mensagem clara e amigável.
    """
    p = (provider or "").strip().lower()
    s = _normalize_size(size)

    if not s:
        return True, ""

    # Robusto: não quebra caso settings.py ainda não tenha supported_sizes
    allowed_map = getattr(CONFIG, "supported_sizes", {}) or {}
    allowed_set = allowed_map.get(p)

    if allowed_set:
        allowed_norm = {str(x).strip().lower() for x in allowed_set}
        if s not in allowed_norm:
            allowed = ", ".join(sorted(allowed_norm))
            msg = (
                f"Size inválido para provider '{provider}': '{size}'. "
                f"Valores suportados: {allowed}. "
                f"Corrija a coluna 'Size' na planilha ou ajuste CONFIG.default_size."
            )
            return False, msg

    return True, ""


# ==============================================================================
# IDEMPOTÊNCIA (padrão mec_tts): não chama API se o arquivo já existe
# ==============================================================================
def _should_skip_if_exists(out_path: Path, overwrite: bool) -> tuple[bool, str]:
    """
    Padrão idêntico ao mec_tts (idempotência forte):

      - Se o arquivo já existe e tem tamanho > 0:
          - overwrite=False => SKIP (não chama API)
          - overwrite=True  => NÃO SKIP (regera)

      - Se o arquivo existe mas tem 0 bytes, tentamos regenerar (não skip).
    """
    try:
        if out_path.exists() and out_path.is_file():
            if out_path.stat().st_size > 0 and not overwrite:
                return True, "Arquivo já existe no disco (válido). Skip para evitar nova chamada à API."
    except OSError as e:
        # Não bloqueia o pipeline — apenas registra o aviso na linha
        return False, f"Falha ao checar existência do arquivo: {e}"

    return False, ""


# ==============================================================================
# PATH BUILDER: onde salvar cada imagem
# ==============================================================================
def _build_output_path(row: dict) -> Path:
    """Monta o caminho de saída da imagem com base nos metadados da planilha."""
    course = (row.get("Course") or "").strip() or "UnknownCourse"
    cefr = (row.get("CEFR") or "").strip() or "UnknownCEFR"

    # Unit/Lesson podem vir como número (pandas) -> converte para string
    unit = str(row.get("Unit") or "").strip() or "0"
    lesson = str(row.get("Lesson") or "").strip().replace("/", "-") or "0"

    # ScreenCode idealmente é obrigatório e único
    screen = (row.get("ScreenCode") or "").strip()

    # Extensão: deriva do OutputFormat (ex.: png, jpg)
    ext = (row.get("OutputFormat")
           or CONFIG.default_output_format or "png").strip().lower()

    return (
        CONFIG.out_images_dir
        / course
        / cefr
        / f"unit{unit}"
        / f"lesson{lesson}"
        / f"{screen}.{ext}"
    )


# ==============================================================================
# PIPELINE PRINCIPAL
# ==============================================================================
def run(use_tqdm: bool = True, limit: int | None = None) -> str:
    """
    Executa o pipeline de geração de imagens a partir da planilha INPUT.
    """
    # Diretórios-base
    ensure_dirs(
        CONFIG.input_excel.parent,
        CONFIG.out_images_dir,
        CONFIG.out_reports_dir,
        CONFIG.base_prompt_txt.parent,
    )

    # Prompt/styling carregados 1x por execução
    base_prompt = load_text(CONFIG.base_prompt_txt)
    negative_prompt = load_text(CONFIG.negative_prompt_txt)

    # Leitura de planilha
    df = read_input_excel()

    # Limite de linhas para smoke tests/local debugging
    if limit is not None:
        df = df.head(limit)

    total_rows = len(df)
    report_path = build_report_path()

    t0 = perf_counter()
    results: list[dict] = []

    iterator = df.to_dict(orient="records")

    # tqdm opcional
    if use_tqdm:
        from tqdm import tqdm
        iterator = tqdm(iterator, total=total_rows, desc="Gerando imagens")

    ok = err = skip = 0

    # Overwrite global (opcional em settings.py)
    overwrite_global = bool(getattr(CONFIG, "overwrite_existing", False))

    # DRY RUN global (igual ao mec_tts: controlado por ENV)
    dry_run = _is_dry_run()
    if dry_run:
        log.warning("MEC_IMAGES_DRY_RUN ativo: NÃO serão feitas chamadas à API (0 custo).")

    for row in iterator:
        out_path = _build_output_path(row)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        provider = row.get("Provider", CONFIG.default_provider)

        # Overwrite por linha (planilha) + global (settings)
        overwrite_row = _truthy(row.get("Overwrite", "NO"))
        overwrite = overwrite_global or overwrite_row

        # ------------------------------------------------------------------
        # IDEMPOTÊNCIA: se já existe no disco, não chama API
        # ------------------------------------------------------------------
        skip_exists, skip_reason = _should_skip_if_exists(out_path, overwrite=overwrite)
        if skip_exists:
            results.append({
                "ScreenCode": row.get("ScreenCode", ""),
                "Course": row.get("Course", ""),
                "CEFR": row.get("CEFR", ""),
                "Unit": row.get("Unit", ""),
                "Lesson": row.get("Lesson", ""),
                "Provider": provider,
                "Model": row.get("Model", CONFIG.default_model),
                "Size": row.get("Size", CONFIG.default_size),
                "OutputFormat": (row.get("OutputFormat") or CONFIG.default_output_format or "png").strip().lower(),
                "RunStatus": "SKIPPED_EXISTS",
                "FilePath": str(out_path),
                "ErrorMessage": skip_reason,
            })
            skip += 1
            continue

        # ------------------------------------------------------------------
        # FAIL-FAST: valida Size antes de chamar engine/API
        # ------------------------------------------------------------------
        ok_size, size_err = _validate_size(provider, row.get("Size", ""))
        if not ok_size:
            results.append({
                "ScreenCode": row.get("ScreenCode", ""),
                "Course": row.get("Course", ""),
                "CEFR": row.get("CEFR", ""),
                "Unit": row.get("Unit", ""),
                "Lesson": row.get("Lesson", ""),
                "Provider": provider,
                "Model": row.get("Model", CONFIG.default_model),
                "Size": row.get("Size", CONFIG.default_size),
                "OutputFormat": (row.get("OutputFormat") or CONFIG.default_output_format or "png").strip().lower(),
                "RunStatus": "ERROR",
                "FilePath": "",
                "ErrorMessage": size_err,
            })
            err += 1
            continue

        # ------------------------------------------------------------------
        # Prompt final (constrói mesmo em DRY RUN para validar pipeline)
        # ------------------------------------------------------------------
        brief = (row.get("PromptBrief", "") or "").strip()
        notes = (row.get("Notes", "") or "").strip()
        if notes:
            brief = f"{brief}\n\nProduction notes:\n{notes}"

        prompt = build_prompt(
            prompt_brief=brief,
            cefr=row.get("CEFR", ""),
            base_prompt=base_prompt,
            negative_prompt=negative_prompt,
        )

        req = ImageRequest(
            prompt=prompt,
            size=row.get("Size", CONFIG.default_size),
            model=row.get("Model", CONFIG.default_model),
            output_format=(row.get("OutputFormat") or CONFIG.default_output_format or "png").strip().lower(),
        )


        # ------------------------------------------------------------------
        # DRY RUN: NÃO chama API
        # ------------------------------------------------------------------
        if dry_run:
            results.append({
                "ScreenCode": row.get("ScreenCode", ""),
                "Course": row.get("Course", ""),
                "CEFR": row.get("CEFR", ""),
                "Unit": row.get("Unit", ""),
                "Lesson": row.get("Lesson", ""),
                "Provider": provider,
                "Model": req.model,
                "Size": req.size,
                "OutputFormat": req.output_format,
                "RunStatus": "DRY_RUN",
                "FilePath": "",
                "ErrorMessage": "Dry run ativo — API não foi chamada.",
            })
            skip += 1
            continue

        # ------------------------------------------------------------------
        # CHAMADA REAL (API)
        # ------------------------------------------------------------------
        engine = get_engine(provider)
        res = engine.generate(req)

        # Persistência e status final
        if res.status == "SUCCESS" and res.bytes_data:
            out_path.write_bytes(res.bytes_data)
            status = "SUCCESS"
            ok += 1
            file_path = str(out_path)
        elif res.status == "ERROR":
            status = "ERROR"
            err += 1
            file_path = ""
        else:
            status = "SKIPPED"
            skip += 1
            file_path = ""

        # Linha de relatório
        results.append({
            "ScreenCode": row.get("ScreenCode", ""),
            "Course": row.get("Course", ""),
            "CEFR": row.get("CEFR", ""),
            "Unit": row.get("Unit", ""),
            "Lesson": row.get("Lesson", ""),
            "Provider": provider,
            "Model": req.model,
            "Size": req.size,
            "OutputFormat": req.output_format,
            "RunStatus": status,
            "FilePath": file_path,
            "ErrorMessage": res.error_message,
        })

    # Relatório final
    df_out = pd.DataFrame(results)
    write_report(report_path, df_out)

    elapsed = perf_counter() - t0
    log.info(f"=== Fim (IMAGES) === OK={ok} ERR={err} SKIP={skip} | Tempo total: {elapsed:0.1f}s")

    return str(report_path.resolve())
