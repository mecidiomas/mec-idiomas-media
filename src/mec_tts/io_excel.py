# Leitura da planilha de entrada do TTS com validação de colunas

import pandas as pd

from .settings import CONFIG


# Colunas obrigatórias esperadas na planilha de entrada
REQUIRED_COLS = ["ScreenCode", "Text", "LanguageCode", "Recipe"]

# Colunas opcionais (criadas automaticamente se não existirem)
# Obs.: Course/CEFR/Unit/Lesson são usados para montar a árvore de saída em `out/`
# (mesmo padrão do mec_images). Se ficarem vazios, o mec_tts cai nos defaults
# (UnknownCourse/UnknownCEFR/unit0/lesson0).
OPTIONAL_COLS = [
    "Course",
    "CEFR",
    "Unit",
    "Lesson",
    "VoiceRole",
    "VoiceName",
    "SpeakingRate",
    "Pitch",
    "Notes",
]


def read_input_excel() -> pd.DataFrame:
    # Lê a planilha de entrada definida nas configurações
    # dtype=str garante consistência dos dados e evita NaN
    df = pd.read_excel(
        CONFIG.input_excel,
        sheet_name=CONFIG.input_sheet,
        dtype=str,
    ).fillna("")

    # Valida a existência das colunas obrigatórias
    for c in REQUIRED_COLS:
        if c not in df.columns:
            raise ValueError(f"Coluna obrigatória ausente na planilha INPUT: {c}")

    # Garante que todas as colunas opcionais existam
    for c in OPTIONAL_COLS:
        if c not in df.columns:
            df[c] = ""

    # Retorna o DataFrame pronto para processamento
    return df