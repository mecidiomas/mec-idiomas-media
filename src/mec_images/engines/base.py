from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol, Dict, Any


@dataclass(frozen=True)
class ImageRequest:
    """
    Requisição mínima para geração de imagem.
    """
    prompt: str
    size: str
    model: str
    output_format: str = "png"


@dataclass
class ImageResult:
    """
    Resultado padronizado de geração de imagem.
    """
    status: str  # SUCCESS | ERROR | SKIPPED
    provider: str
    model: str
    size: str
    output_format: str
    bytes_data: Optional[bytes] = None
    error_message: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)


class ImageEngine(Protocol):
    provider_name: str

    def generate(self, req: ImageRequest) -> ImageResult:
        ...
