# ARCHITECTURE – MEC IDIOMAS MEDIA

## Visão Geral
O projeto **MEC IDIOMAS MEDIA** é uma solução modular para produção de mídias educacionais, composta por três subprojetos principais:

- TTS (Text-to-Speech)
- VIDEO (Geração de vídeos)
- IMAGES (Geração de imagens)

Todos os módulos compartilham um núcleo comum (**CORE**).

## Arquitetura em Camadas

```text
+-----------------------------+
| Interfaces / Scripts        |
+-----------------------------+
| Módulos (TTS / Video / Img) |
+-----------------------------+
| Core Compartilhado          |
+-----------------------------+
| Infraestrutura / APIs       |
+-----------------------------+
```

## Core
Responsável por:
- Configurações globais
- Resolução de caminhos
- Logging e relatórios
- Regras institucionais

## Módulos
Cada módulo:
- Possui README próprio
- Implementa sua lógica específica
- Usa o CORE como base

## Fluxo Geral
1. Entrada estruturada (planilhas, prompts ou parâmetros)
2. Processamento automatizado
3. Geração de mídia
4. Relatórios e auditoria

---
Documento arquitetural oficial – MEC Idiomas / IFRS.
