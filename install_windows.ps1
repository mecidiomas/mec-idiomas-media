<# 
MEC IDIOMAS MEDIA — Script de instalação (Windows / PowerShell)

Objetivo:
- Criar/atualizar ambiente virtual (venv)
- Instalar dependências globais e/ou por módulo (core/tts/video/images)
- Validar pré-requisitos mínimos (Python, pip)
- Registrar instruções claras e padronizadas para uso institucional

Uso (PowerShell):
  # 1) Permitir execução temporariamente (somente nesta sessão):
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

  # 2) Rodar o instalador:
  .\scripts\install_windows.ps1 -Module tts

Parâmetros:
  -Module          : all | core | tts | video | images    (padrão: all)
  -Python          : caminho do python (padrão: python)
  -VenvDir         : pasta do venv (padrão: .venv)
  -ForceRecreate   : recria o venv do zero
  -NoUpgradePip    : não atualiza pip/setuptools/wheel
  -NoInstall       : valida pré-requisitos e venv, mas não instala pacotes
  -VerboseInstall  : mostra output detalhado do pip

Observações:
- Este script não cria nem copia credenciais do Google Cloud. Para TTS:
  - Garanta que existe: keys/google/credentials.json
  - OU defina: GOOGLE_APPLICATION_CREDENTIALS apontando para seu arquivo JSON.
- Recomenda-se executar a partir da raiz do repositório mec-idiomas-media.
#>

[CmdletBinding()]
param(
  [ValidateSet("all","core","tts","video","images")]
  [string]$Module = "all",

  [string]$Python = "python",

  [string]$VenvDir = ".venv",

  [switch]$ForceRecreate,

  [switch]$NoUpgradePip,

  [switch]$NoInstall,

  [switch]$VerboseInstall
)

$ErrorActionPreference = "Stop"

function Write-Section([string]$Title) {
  Write-Host ""
  Write-Host "=== $Title ===" -ForegroundColor Cyan
}

function Fail([string]$Message) {
  Write-Host ""
  Write-Host "ERRO: $Message" -ForegroundColor Red
  exit 1
}

function Resolve-RepoRoot() {
  # Considera que o script fica em scripts/ e sobe um nível (raiz)
  $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
  $root = Resolve-Path (Join-Path $scriptPath "..")
  return $root
}

function Test-Command([string]$Cmd) {
  $null = Get-Command $Cmd -ErrorAction SilentlyContinue
  return $?
}

function Run([string]$Cmd, [string[]]$Args) {
  $argsJoined = $Args -join " "
  Write-Host ">> $Cmd $argsJoined" -ForegroundColor DarkGray
  & $Cmd @Args
  if ($LASTEXITCODE -ne 0) { Fail "Comando falhou ($LASTEXITCODE): $Cmd $argsJoined" }
}

function Ensure-Python() {
  Write-Section "Validando Python"
  if (-not (Test-Command $Python)) {
    Fail "Python não encontrado. Instale Python 3.10+ e garanta 'python' no PATH (ou passe -Python)."
  }

  $ver = & $Python -c "import sys; print('.'.join(map(str, sys.version_info[:3])))"
  if (-not $ver) { Fail "Não foi possível obter versão do Python." }

  # Validação simples de major/minor
  $parts = $ver.Split(".")
  $major = [int]$parts[0]
  $minor = [int]$parts[1]

  if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
    Fail "Python $ver detectado. Requer Python 3.10+."
  }

  Write-Host "OK: Python $ver" -ForegroundColor Green
}

function Ensure-Venv([string]$Root, [string]$Venv) {
  Write-Section "Preparando ambiente virtual"
  $venvPath = Join-Path $Root $Venv

  if ($ForceRecreate -and (Test-Path $venvPath)) {
    Write-Host "Removendo venv existente: $venvPath" -ForegroundColor Yellow
    Remove-Item -Recurse -Force $venvPath
  }

  if (-not (Test-Path $venvPath)) {
    Write-Host "Criando venv em: $venvPath" -ForegroundColor Yellow
    Run $Python @("-m","venv",$venvPath)
  } else {
    Write-Host "Venv existente: $venvPath" -ForegroundColor Green
  }

  $pythonVenv = Join-Path $venvPath "Scripts\python.exe"
  if (-not (Test-Path $pythonVenv)) {
    Fail "Python do venv não encontrado em: $pythonVenv"
  }

  return $pythonVenv
}

function Upgrade-Pip([string]$PythonVenv) {
  if ($NoUpgradePip) {
    Write-Host "Pulando atualização do pip (NoUpgradePip)." -ForegroundColor Yellow
    return
  }

  Write-Section "Atualizando pip/setuptools/wheel"
  Run $PythonVenv @("-m","pip","install","--upgrade","pip","setuptools","wheel")
}

function Install-Requirements([string]$Root, [string]$PythonVenv, [string]$ModuleName) {
  if ($NoInstall) {
    Write-Host "NoInstall: pulando instalação de pacotes." -ForegroundColor Yellow
    return
  }

  Write-Section "Instalando dependências ($ModuleName)"

  $pipArgsBase = @("-m","pip","install")
  if (-not $VerboseInstall) { $pipArgsBase += @("-q") }

  # 1) Globais (raiz)
  $reqRoot = Join-Path $Root "requirements.txt"
  if (Test-Path $reqRoot) {
    Run $PythonVenv ($pipArgsBase + @("-r",$reqRoot))
  } else {
    Write-Host "Aviso: requirements.txt (raiz) não encontrado." -ForegroundColor Yellow
  }

  # 2) Por módulo (arquivos padrões, conforme INSTALL.md)
  $map = @{
    "core"   = "core\requirements_core.txt"
    "tts"    = "tts\requirements_tts.txt"
    "video"  = "video\requirements_video.txt"
    "images" = "images\requirements_images.txt"
  }

  if ($ModuleName -eq "all") {
    foreach ($k in @("core","tts","video","images")) {
      $rel = $map[$k]
      $req = Join-Path $Root $rel
      if (Test-Path $req) {
        Run $PythonVenv ($pipArgsBase + @("-r",$req))
      } else {
        Write-Host "Aviso: $rel não encontrado." -ForegroundColor Yellow
      }
    }
  } else {
    $rel = $map[$ModuleName]
    $req = Join-Path $Root $rel
    if (Test-Path $req) {
      Run $PythonVenv ($pipArgsBase + @("-r",$req))
    } else {
      Fail "Arquivo de requirements não encontrado: $rel"
    }
  }

  Write-Host "OK: dependências instaladas." -ForegroundColor Green
}

function Post-Checks([string]$Root, [string]$ModuleName) {
  Write-Section "Validações pós-instalação"

  # Verificação básica do pacote (import)
  $cmd = "import sys; print('Python OK:', sys.version.split()[0])"
  & $pythonVenv -c $cmd | Out-Host

  if ($ModuleName -eq "tts" -or $ModuleName -eq "all") {
    $credPath = Join-Path $Root "keys\google\credentials.json"
    if (Test-Path $credPath) {
      Write-Host "TTS: credentials.json encontrado em keys/google/credentials.json" -ForegroundColor Green
    } else {
      Write-Host "TTS: credentials.json NÃO encontrado em keys/google/credentials.json" -ForegroundColor Yellow
      Write-Host "     Defina GOOGLE_APPLICATION_CREDENTIALS apontando para um JSON válido ou adicione o arquivo no caminho esperado." -ForegroundColor Yellow
    }
  }

  Write-Host ""
  Write-Host "Próximos passos (VS Code):" -ForegroundColor Cyan
  Write-Host "1) Abra o projeto no VS Code (raiz)" -ForegroundColor Gray
  Write-Host "2) Selecione o interpretador: $VenvDir\Scripts\python.exe" -ForegroundColor Gray
  Write-Host "3) Execute uma configuração do launch.json (DEV DRY RUN ou PROD REAL)" -ForegroundColor Gray
}

# ===== MAIN =====
$root = Resolve-RepoRoot
Set-Location $root

Ensure-Python
$pythonVenv = Ensure-Venv -Root $root -Venv $VenvDir
Upgrade-Pip -PythonVenv $pythonVenv
Install-Requirements -Root $root -PythonVenv $pythonVenv -ModuleName $Module
Post-Checks -Root $root -ModuleName $Module

Write-Section "Concluído"
Write-Host "Ambiente pronto. Venv: $VenvDir" -ForegroundColor Green
