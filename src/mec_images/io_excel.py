import pandas as pd
from .settings import CONFIG

REQUIRED_COLS = [
    "ScreenCode",
    "PromptBrief",
    "Course",
    "CEFR",
    "Unit",
    "Lesson",
]

OPTIONAL_COLS = [
    "Provider",
    "Model",
    "Size",
    "OutputFormat",
    "Notes",
    # já suportados no runner via row.get()
    "Overwrite",
    "StyleRefImage",
    "StyleRefStrength",
]

def read_input_excel() -> pd.DataFrame:
    df = pd.read_excel(
        CONFIG.input_excel,
        sheet_name=CONFIG.input_sheet,
        dtype=str
    ).fillna("")

    for c in REQUIRED_COLS:
        if c not in df.columns:
            raise ValueError(f"Coluna obrigatória ausente na planilha INPUT (IMAGES): {c}")

    for c in OPTIONAL_COLS:
        if c not in df.columns:
            df[c] = ""

    # Defaults globais
    df["Provider"] = df["Provider"].replace("", CONFIG.default_provider)
    df["Model"] = df["Model"].replace("", CONFIG.default_model)
    df["Size"] = df["Size"].replace("", CONFIG.default_size)
    df["OutputFormat"] = df["OutputFormat"].replace("", CONFIG.default_output_format)

    return df
