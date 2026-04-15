from pathlib import Path


def load_text(path: Path) -> str:
    """Lê um arquivo .txt (prompt base/negativo) e retorna texto limpo."""
    return path.read_text(encoding="utf-8").strip()


def build_prompt(prompt_brief, cefr, base_prompt, negative_prompt):

    cefr_rules = {
        "A1": "Keep the scene very simple, with 1-2 characters and minimal background.",
        "A2": "Simple contextual scene with limited objects.",
        "B1": "Identifiable environment with moderate contextual detail.",
        "B2": "Context-rich situation but still clean and readable."
    }

    cefr_instruction = cefr_rules.get((cefr or "").strip(), "")

    parts = [
        base_prompt.strip(),
        "Scene description:",
        (prompt_brief or "").strip(),
        "Pedagogical guidance:",
        cefr_instruction,
        "STRICTLY AVOID:",
        negative_prompt.strip(),
    ]

    return "\n\n".join([p for p in parts if p])
