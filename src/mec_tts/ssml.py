# Helpers para trabalhar com templates SSML

def should_use_ssml_prosody(template: str) -> bool:
    # Converte o template para minúsculas para facilitar a verificação
    tl = template.lower()

    # Verifica se o template já contém a tag <prosody>
    if "<prosody" in tl:
        return True

    # Verifica se o template usa placeholders de rate ou pitch
    if "{rate}" in template or "{pitch}" in template:
        return True

    # Caso contrário, não é necessário aplicar prosody via SSML
    return False


def build_ssml(template: str, text: str, speaking_rate: float, pitch: float) -> str:
    # Substitui o placeholder principal de texto
    out = template.replace("{text}", text)

    # Aplica rate e pitch apenas se os placeholders existirem no template
    if "{rate}" in out or "{pitch}" in out:
        # Converte o speaking_rate para porcentagem exigida pelo SSML
        rate_pct = f"{int(round(speaking_rate * 100))}%"
        out = out.replace("{rate}", rate_pct)

        # Converte o pitch para semitons (st), com sinal quando necessário
        pitch_str = "0st" if pitch == 0 else f"{pitch:+.0f}st"
        out = out.replace("{pitch}", pitch_str)

    # Retorna o SSML final pronto para síntese
    return out