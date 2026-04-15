# Criação do cliente autenticado do Google Cloud Text-to-Speech

from google.cloud import texttospeech
from google.oauth2 import service_account

from .settings import CONFIG


def get_google_client() -> texttospeech.TextToSpeechClient:
    # Verifica se o arquivo de credenciais existe
    if not CONFIG.google_credentials.exists():
        raise FileNotFoundError(
            f"Credenciais não encontradas em: {CONFIG.google_credentials.resolve()}\n"
            "Coloque o service account JSON em keys/google/credentials.json "
            "e não versione este arquivo no Git."
        )

    # Carrega as credenciais do service account
    credentials = service_account.Credentials.from_service_account_file(
        CONFIG.google_credentials
    )

    # Retorna o cliente autenticado do Google Text-to-Speech
    return texttospeech.TextToSpeechClient(credentials=credentials)