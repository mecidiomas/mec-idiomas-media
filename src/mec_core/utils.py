# Biblioteca para cálculo de hash criptográfico
import hashlib

# Manipulação de caminhos de arquivos
from pathlib import Path

# Tipagens genéricas e opcionais
from typing import Any, Optional


def ensure_dirs(*dirs: Path) -> None:
    # Cria diretórios, caso não existam (recursivamente)
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def safe_str(x: Any) -> str:
    # Converte valores nulos em string vazia e remove espaços extras
    return "" if x is None else str(x).strip()


def parse_optional_float(x: Any) -> Optional[float]:
    # Converte valor para float, se possível; retorna None se vazio ou inválido
    s = safe_str(x)
    if not s:
        return None
    try:
        # Aceita separador decimal vírgula ou ponto
        return float(s.replace(",", "."))
    except ValueError:
        return None


def compute_sha256(file_path: Path) -> str:
    # Calcula o hash SHA-256 de um arquivo (leitura em blocos)
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()