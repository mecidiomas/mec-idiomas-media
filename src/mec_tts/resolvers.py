# Resolvedores de parâmetros (idioma, receita, voz, pitch, encoding)

from typing import Any, Dict
from google.cloud import texttospeech

from mec_core.utils import safe_str

from typing import Any, Dict, Tuple
from mec_core.utils import safe_str

def resolve_voice(
    language_code: str,
    voice_role: str,
    voice_name_override: str,
    recipes_cfg: Dict[str, Any],
) -> Tuple[str, Dict[str, Any]]:
    """
    Resolve voz e possíveis overrides (speakingRate/pitch/volumeGainDb) vindos do preset.
    Formatos aceitos no voicePresets[language_code][voice_role]:
      - string: "es-ES-Neural2-F"
      - dict: {"voice": "...", "speakingRate": 0.97, "pitch": -1.0, "volumeGainDb": 0}
    Prioridade:
      1) override na planilha (VoiceName)
      2) preset do idioma + role
      3) fallback global
    """
    override = safe_str(voice_name_override)
    if override:
        return override, {}

    presets = recipes_cfg.get("voicePresets", {})
    lang_map = presets.get(language_code, {}) if isinstance(presets, dict) else {}

    preset = lang_map.get(voice_role)

    # Caso 1: preset é string
    if isinstance(preset, str) and safe_str(preset):
        return safe_str(preset), {}

    # Caso 2: preset é dict com campo "voice"
    if isinstance(preset, dict):
        v = safe_str(preset.get("voice"))
        if v:
            # retorna overrides junto
            overrides = {
                k: preset.get(k)
                for k in ("speakingRate", "pitch", "volumeGainDb")
                if k in preset and preset.get(k) is not None
            }
            return v, overrides

    # Fallback final
    return safe_str(recipes_cfg.get("defaults", {}).get("voiceFallback", "en-US-Neural2-F")), {}


def resolve_language_code(language_code: str, recipes_cfg: Dict[str, Any]) -> str:
    # Usa o LanguageCode da planilha, se informado; senão aplica fallback do config
    lc = safe_str(language_code)
    if lc:
        return lc
    return safe_str(recipes_cfg.get("defaults", {}).get("languageFallback", "en-US"))


def resolve_recipe(recipe: str, recipes_cfg: Dict[str, Any]) -> Dict[str, Any]:
    # Retorna a "receita" definida no config; se não existir, usa defaults
    r = safe_str(recipe)
    recipes = recipes_cfg.get("recipes", {})
    defaults = recipes_cfg.get("defaults", {})

    if r in recipes:
        return recipes[r]

    # Receita padrão mínima para manter o pipeline funcionando
    return {
        "speakingRate": defaults.get("speakingRate", 1.0),
        "pitch": defaults.get("pitch", 0),
        "volumeGainDb": defaults.get("volumeGainDb", 0),
        "ssmlTemplate": defaults.get("ssmlTemplateFallback", "narration_basic"),
    }


def normalize_voice_role(raw_role: str, voice_role_aliases: Dict[str, str]) -> str:
    # Normaliza o papel da voz (ex.: aliases da planilha -> nomes internos)
    r = safe_str(raw_role)
    if not r:
        return "narrator"
    if r in voice_role_aliases:
        return voice_role_aliases[r]
    return r


def resolve_voice_name(
    language_code: str,
    voice_role: str,
    voice_name_override: str,
    recipes_cfg: Dict[str, Any],
) -> str:
    # Prioridade: override na planilha > preset do config > fallback global
    override = safe_str(voice_name_override)
    if override:
        return override

    presets = recipes_cfg.get("voicePresets", {})
    lang_map = presets.get(language_code, {})

    if voice_role in lang_map and safe_str(lang_map.get(voice_role)):
        return lang_map[voice_role]

    return safe_str(recipes_cfg.get("defaults", {}).get("voiceFallback", "en-US-Neural2-F"))


def resolve_pitch_for_character(recipe_pitch: Any, voice_role: str) -> float:
    # Permite pitch "character" (ajuste automático por personagem)
    if isinstance(recipe_pitch, str) and recipe_pitch.strip().lower() == "character":
        if voice_role == "characterA":
            return 1.0
        if voice_role == "characterB":
            return -1.0
        return 0.0

    # Caso contrário, tenta converter para float; fallback 0.0
    try:
        return float(recipe_pitch)
    except Exception:
        return 0.0


def resolve_audio_encoding(recipes_cfg: Dict[str, Any]) -> texttospeech.AudioEncoding:
    # Converte string do config para enum do Google TTS (com fallback MP3)
    enc = safe_str(recipes_cfg.get("defaults", {}).get("audioEncoding", "MP3")).upper()

    mapping = {
        "MP3": texttospeech.AudioEncoding.MP3,
        "OGG_OPUS": texttospeech.AudioEncoding.OGG_OPUS,
        "LINEAR16": texttospeech.AudioEncoding.LINEAR16,
        "MULAW": texttospeech.AudioEncoding.MULAW,
        "ALAW": texttospeech.AudioEncoding.ALAW,
    }

    return mapping.get(enc, texttospeech.AudioEncoding.MP3)