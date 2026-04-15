# INSTALL.md – Instalação e Configuração do MEC IDIOMAS MEDIA

Este documento descreve **passo a passo**, em ambiente **Windows**, como preparar o ambiente de desenvolvimento e execução dos projetos que compõem o **MEC IDIOMAS MEDIA**.

---

## 1. Pré-requisitos gerais

- **Sistema operacional**: Windows 10 ou superior  
- **Python**: versão **3.10 ou superior**
- **Git** (opcional, mas recomendado)
- **Conta Google Cloud** (obrigatória para o módulo TTS)

---

## 2. Estrutura de dependências

As dependências do projeto estão **intencionalmente separadas** por módulo, para evitar instalações desnecessárias.

```text
mec-idiomas-media/
├── requirements.txt              # dependências mínimas globais
├── core/
│   └── requirements_core.txt     # utilitários compartilhados
├── tts/
│   └── requirements_tts.txt      # Text-to-Speech
├── video/
│   └── requirements_video.txt    # Geração de vídeos
├── images/
│   └── requirements_images.txt   # Geração de imagens
├── INSTALL.md
├── ARCHITECTURE.md
├── GOVERNANCE.md
```

### Quando usar cada arquivo

| Situação | Arquivo |
|--------|--------|
| Setup mínimo do repositório | `requirements.txt` |
| Desenvolvimento de utilitários comuns | `requirements_core.txt` |
| Produção de áudios (TTS) | `requirements_tts.txt` |
| Produção de vídeos | `requirements_video.txt` |
| Produção de imagens | `requirements_images.txt` |

---

## 3. Instalação do Python no Windows

1. Baixe o Python em: https://www.python.org/downloads/
2. Durante a instalação:
   - ✅ Marque **Add Python to PATH**
   - ✅ Escolha **Install for all users**
3. Verifique a instalação:

```powershell
python --version
```

---

## 4. Criação do ambiente virtual (recomendado)

No diretório raiz do projeto:

```powershell
python -m venv .venv
```

Ative o ambiente virtual:

```powershell
.venv\Scripts\activate
```

Se houver erro de política de execução:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

---

## 5. Instalação das dependências

### Instalação mínima (obrigatória)

```powershell
pip install -r requirements.txt
pip install -r core/requirements_core.txt
```

### Instalação por módulo

**TTS (áudios):**
```powershell
pip install -r tts/requirements_tts.txt
```

**Vídeo:**
```powershell
pip install -r video/requirements_video.txt
```

**Imagens:**
```powershell
pip install -r images/requirements_images.txt
```

> ⚠️ Instale **apenas** os módulos que você irá utilizar.

---

## 6. Configuração do Google Cloud (apenas TTS)

1. Criar um projeto no Google Cloud Console
2. Ativar a API **Text-to-Speech**
3. Criar uma **Service Account**
4. Gerar a chave JSON

Salvar o arquivo em:

```text
keys/google/credentials.json
```

### Variável de ambiente

**Temporária (sessão atual):**
```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\caminho\para\credentials.json"
```

**Permanente:**
```powershell
setx GOOGLE_APPLICATION_CREDENTIALS "C:\caminho\para\credentials.json"
```

---

## 7. Execução dos projetos

Cada módulo possui seu próprio README com instruções específicas:

- `README_MEC_IDIOMAS_MEDIA_TTS.md`
- `README_MEC_IDIOMAS_MEDIA_VIDEO.md`
- `README_MEC_IDIOMAS_MEDIA_IMAGES.md`
- `README_MEC_IDIOMAS_MEDIA_CORE.md`

---

## 8. Documentação complementar

- 📐 **ARCHITECTURE.md** – visão arquitetural e fluxos
- 🏛 **GOVERNANCE.md** – regras institucionais, uso e segurança

---

Desenvolvido por  
**Equipe MEC Idiomas – IFRS**
