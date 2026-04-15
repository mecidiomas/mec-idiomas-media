# Síntese de uma linha (um áudio) com base em input + config

import os
import time
from datetime import datetime
from typing import Any, Dict, Tuple
from pathlib import Path

from google.cloud import texttospeech

from mec_core.utils import safe_str, parse_optional_float, compute_sha256
from .settings import CONFIG
from .resolvers import (
    resolve_language_code,
    resolve_recipe,
    normalize_voice_role,
    resolve_voice_name,  # mantido, mas vamos envolver com safe resolver abaixo
    resolve_pitch_for_character,
    resolve_audio_encoding,
)
from .ssml import should_use_ssml_prosody, build_ssml

# ------------------------------------------------------------
# DRY RUN por flag (não chama API, não grava arquivo)
# Controlado por variável de ambiente: MEC_TTS_DRY_RUN=true|false
# ------------------------------------------------------------
DRY_RUN = os.getenv("MEC_TTS_DRY_RUN", "false").strip().lower() == "true"


def _build_output_path(row: Dict[str, Any], screen_code: str, ext: str) -> Path:
    course = safe_str(row.get("Course")) or "UnknownCourse"
    cefr = safe_str(row.get("CEFR")) or "UnknownCEFR"
    unit = safe_str(row.get("Unit")) or "0"
    lesson = safe_str(row.get("Lesson")).replace("/", "-") or "0"

    return (
        CONFIG.out_audio_dir
        / course
        / cefr
        / f"unit{unit}"
        / f"lesson{lesson}"
        / f"{screen_code}.{ext}"
    )


def _resolve_voice_and_overrides(
    lang_code: str,
    voice_role: str,
    row: Dict[str, Any],
    recipes_cfg: Dict[str, Any],
) -> Tuple[str, Dict[str, Any]]:
    """
    Resolve a VoiceName final (string) e overrides opcionais vindos do preset.
    Compatível com:
      - preset string: "es-ES-Neural2-F"
      - preset dict: {"voice": "...", "speakingRate": 0.97, "pitch": -1.0, "volumeGainDb": 0}

    Prioridade:
      1) VoiceName da planilha
      2) voicePresets[lang_code][voice_role]
      3) voiceFallback
    """
    # 1) Override explícito da planilha
    voice_name_override = safe_str(row.get("VoiceName"))
    if voice_name_override:
        return voice_name_override, {}

    presets = recipes_cfg.get("voicePresets", {})
    lang_map = presets.get(lang_code, {}) if isinstance(presets, dict) else {}

    preset = lang_map.get(voice_role)

    # preset como string
    if isinstance(preset, str) and safe_str(preset):
        return safe_str(preset), {}

    # preset como dict
    if isinstance(preset, dict):
        v = safe_str(preset.get("voice"))
        if v:
            overrides = {}
            if preset.get("speakingRate") is not None:
                overrides["speakingRate"] = preset.get("speakingRate")
            if preset.get("pitch") is not None:
                overrides["pitch"] = preset.get("pitch")
            if preset.get("volumeGainDb") is not None:
                overrides["volumeGainDb"] = preset.get("volumeGainDb")
            return v, overrides

    # 3) fallback
    fallback = safe_str(recipes_cfg.get("defaults", {}).get("voiceFallback", "en-US-Neural2-F"))
    return fallback, {}


def synthesize_one(
    client: texttospeech.TextToSpeechClient,
    row: Dict[str, Any],
    recipes_cfg: Dict[str, Any],
    ssml_cfg: Dict[str, Any],
) -> Dict[str, Any]:

    screen_code = safe_str(row.get("ScreenCode"))
    text = safe_str(row.get("Text"))
    recipe_name = safe_str(row.get("Recipe"))

    defaults = recipes_cfg.get("defaults", {})
    templates = ssml_cfg.get("templates", {})

    if not screen_code or not text:
        return {
            "ScreenCode": screen_code,
            "Status": "SKIPPED",
            "ErrorCode": "EmptyInput",
            "ErrorMessage": "ScreenCode ou Text vazio.",
            "GeneratedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "InputNotes": safe_str(row.get("Notes")),
        }

    # Resolve idioma e receita
    lang_code = resolve_language_code(row.get("LanguageCode", ""), recipes_cfg)
    recipe_cfg = resolve_recipe(recipe_name, recipes_cfg)

    # Resolve VoiceRole
    voice_role_aliases = recipes_cfg.get(
        "voiceRoleAliases",
        {"A": "characterA", "B": "characterB", "N": "narrator"},
    )
    voice_role = normalize_voice_role(row.get("VoiceRole", ""), voice_role_aliases)

    # Resolve VoiceName + overrides do preset (idade/gênero)
    voice_name, voice_overrides = _resolve_voice_and_overrides(lang_code, voice_role, row, recipes_cfg)

    # Overrides numéricos (planilha)
    sr_override = parse_optional_float(row.get("SpeakingRate"))
    pitch_override = parse_optional_float(row.get("Pitch"))
    # (não existe coluna de volume na planilha hoje; então sem override de planilha)

    # Overrides do preset (só entram se planilha não definir)
    sr_preset = voice_overrides.get("speakingRate")
    pitch_preset = voice_overrides.get("pitch")
    vol_preset = voice_overrides.get("volumeGainDb")

    # Define parâmetros finais usados na síntese
    speaking_rate_used = (
        sr_override
        if sr_override is not None
        else (
            float(sr_preset)
            if sr_preset is not None
            else float(recipe_cfg.get("speakingRate", defaults.get("speakingRate", 1.0)))
        )
    )

    pitch_used = (
        pitch_override
        if pitch_override is not None
        else (
            float(pitch_preset)
            if pitch_preset is not None
            else resolve_pitch_for_character(recipe_cfg.get("pitch", 0), voice_role)
        )
    )

    volume_gain_used = (
        float(vol_preset)
        if vol_preset is not None
        else float(recipe_cfg.get("volumeGainDb", defaults.get("volumeGainDb", 0)))
    )

    # Seleciona template SSML
    template_name = safe_str(
        recipe_cfg.get("ssmlTemplate", defaults.get("ssmlTemplateFallback", "narration_basic"))
    )
    template = templates.get(template_name) or templates.get(
        defaults.get("ssmlTemplateFallback", "narration_basic")
    )
    if not template:
        raise ValueError(f"Template SSML não encontrado: {template_name}")

    # Monta SSML final
    ssml = build_ssml(template=template, text=text, speaking_rate=speaking_rate_used, pitch=pitch_used)

    # Define encoding, sample rate e nome do arquivo
    audio_encoding = resolve_audio_encoding(recipes_cfg)
    sample_rate = int(defaults.get("sampleRateHertz", 24000))
    ext = "mp3" if audio_encoding == texttospeech.AudioEncoding.MP3 else "ogg"

    audio_file_name = f"{screen_code}.{ext}"
    audio_path = _build_output_path(row=row, screen_code=screen_code, ext=ext)

    audio_path.parent.mkdir(parents=True, exist_ok=True)

    if DRY_RUN:
        return {
            "ScreenCode": screen_code,
            "Status": "DRY_RUN",
            "AudioFileName": audio_file_name,
            "AudioPath": str(audio_path.resolve()),
            "LanguageCode": lang_code,
            "VoiceRole": voice_role,
            "VoiceName": voice_name,
            "Recipe": recipe_name,
            "SpeakingRateUsed": speaking_rate_used,
            "PitchUsed": pitch_used,
            "VolumeGainDbUsed": volume_gain_used,
            "SsmlTemplateUsed": template_name,
            "AudioEncoding": "MP3" if ext == "mp3" else ext.upper(),
            "SampleRateHertz": sample_rate,
            "FileSizeBytes": 0,
            "HashSHA256": "",
            "ProcessingTimeMs": 0,
            "RetryCount": 0,
            "ErrorCode": "",
            "ErrorMessage": "DRY RUN ativo (MEC_TTS_DRY_RUN=true). Nenhum áudio foi gerado.",
            "GeneratedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "InputNotes": safe_str(row.get("Notes")),
        }

    if audio_path.exists():
        return {
            "ScreenCode": screen_code,
            "Status": "SKIPPED",
            "AudioFileName": audio_file_name,
            "AudioPath": str(audio_path.resolve()),
            "LanguageCode": lang_code,
            "VoiceRole": voice_role,
            "VoiceName": voice_name,
            "Recipe": recipe_name,
            "SpeakingRateUsed": speaking_rate_used,
            "PitchUsed": pitch_used,
            "VolumeGainDbUsed": volume_gain_used,
            "SsmlTemplateUsed": template_name,
            "AudioEncoding": "MP3" if ext == "mp3" else ext.upper(),
            "SampleRateHertz": sample_rate,
            "FileSizeBytes": audio_path.stat().st_size,
            "HashSHA256": compute_sha256(audio_path),
            "ProcessingTimeMs": 0,
            "RetryCount": 0,
            "ErrorCode": "AlreadyGenerated",
            "ErrorMessage": "Áudio já existe. Geração ignorada.",
            "GeneratedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "InputNotes": safe_str(row.get("Notes")),
        }

    # Monta request de síntese
    synthesis_input = texttospeech.SynthesisInput(ssml=ssml)
 
    # Agora voice_name é GARANTIDO string (não dict), evitando o erro de ProtoType/DESCRIPTOR
    voice_params = texttospeech.VoiceSelectionParams(language_code=lang_code, name=voice_name)

    template_controls_prosody = should_use_ssml_prosody(template)

    audio_config = texttospeech.AudioConfig(
        audio_encoding=audio_encoding,
        sample_rate_hertz=sample_rate,
        speaking_rate=1.0 if template_controls_prosody else speaking_rate_used,
        pitch=0.0 if template_controls_prosody else pitch_used,
        volume_gain_db=volume_gain_used,
    )

    status = "SUCCESS"
    error_code = ""
    error_message = ""
    retry_count = 0
    audio_bytes = b""

    t0 = time.time()

    for attempt in range(CONFIG.max_retries + 1):
        try:
            resp = client.synthesize_speech(
                request={"input": synthesis_input, "voice": voice_params, "audio_config": audio_config}
            )
            audio_bytes = resp.audio_content
            break
        except Exception as e:
            retry_count = attempt
            status = "ERROR"
            error_code = e.__class__.__name__
            error_message = str(e)[:500]
            if attempt < CONFIG.max_retries:
                time.sleep(CONFIG.retry_backoff_sec * (attempt + 1))

    processing_ms = int((time.time() - t0) * 1000)

    if status == "SUCCESS" and audio_bytes:
        audio_path.write_bytes(audio_bytes)
        file_hash = compute_sha256(audio_path)
        file_size = audio_path.stat().st_size
    else:
        file_hash = ""
        file_size = 0

    return {
        "ScreenCode": screen_code,
        "Status": status,
        "AudioFileName": audio_file_name if status == "SUCCESS" else "",
        "AudioPath": str(audio_path.resolve()) if status == "SUCCESS" else "",
        "LanguageCode": lang_code,
        "VoiceRole": voice_role,
        "VoiceName": voice_name,
        "Recipe": recipe_name,
        "SpeakingRateUsed": speaking_rate_used,
        "PitchUsed": pitch_used,
        "VolumeGainDbUsed": volume_gain_used,
        "SsmlTemplateUsed": template_name,
        "AudioEncoding": "MP3" if ext == "mp3" else ext.upper(),
        "SampleRateHertz": sample_rate,
        "FileSizeBytes": file_size,
        "HashSHA256": file_hash,
        "ProcessingTimeMs": processing_ms,
        "RetryCount": retry_count,
        "ErrorCode": error_code,
        "ErrorMessage": error_message,
        "GeneratedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "InputNotes": safe_str(row.get("Notes")),
    }
