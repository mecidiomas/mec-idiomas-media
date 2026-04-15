import base64
from typing import Optional

from openai import OpenAI

from .base import ImageRequest, ImageResult


class OpenAIImageEngine:
    provider_name = "openai"

    def __init__(self) -> None:
        self.client = OpenAI()

    def _mk_result(
        self,
        req: ImageRequest,
        *,
        status: str,
        bytes_data: bytes | None = None,
        error_message: Optional[str] = None,
    ) -> ImageResult:
        return ImageResult(
            status=status,
            bytes_data=bytes_data,
            error_message=error_message or "",
            provider="openai",
            model=req.model,
            size=req.size,
            output_format=req.output_format,
        )

    def generate(self, req: ImageRequest) -> ImageResult:
        try:
            response = self.client.images.generate(
                model=req.model,
                prompt=req.prompt,
                size=req.size,
                n=1,
            )
            img_b64 = response.data[0].b64_json
            return self._mk_result(req, status="SUCCESS", bytes_data=base64.b64decode(img_b64))
        except Exception as e:
            return self._mk_result(req, status="ERROR", error_message=str(e))
