# Leitura de arquivos JSON de configuração

import json
from pathlib import Path
from typing import Any, Dict, Union


def load_json(path: Union[str, Path]) -> Dict[str, Any]:
    # Converte para Path e resolve para caminho absoluto
    json_path = Path(path).expanduser().resolve()

    # Verifica se o arquivo existe
    if not json_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {json_path}")

    # Lê e retorna o conteúdo JSON
    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)