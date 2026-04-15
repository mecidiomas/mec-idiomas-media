# Helpers de paths para evitar erros quando o script é executado fora da pasta do projeto

from pathlib import Path
from typing import Union


def resolve_path(base_dir: Path, p: Union[str, Path]) -> Path:
    # Resolve caminho relativo ao base_dir e normaliza para absoluto
    path = Path(p).expanduser()
    return (base_dir / path).resolve() if not path.is_absolute() else path.resolve()