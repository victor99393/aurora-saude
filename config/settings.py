"""Configurações centrais do Portal Saúde & Bem-Estar.

Tudo que muda entre máquina local, Render e Vercel vem de variáveis de ambiente
(ou do arquivo .env em desenvolvimento).
"""
import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# A Vercel define VERCEL=1; o Render define RENDER=true.
EM_VERCEL = bool(os.getenv("VERCEL"))
EM_PRODUCAO = EM_VERCEL or bool(os.getenv("RENDER"))

if not EM_PRODUCAO:
    load_dotenv(BASE_DIR / ".env")

# --- Uploads -----------------------------------------------------------------
STATIC_DIR = BASE_DIR / "static"
UPLOAD_BASE_DIR = STATIC_DIR / "uploads" / "evolucao"   # static/uploads/evolucao/<user_id>/
UPLOAD_URL_PREFIX = "uploads/evolucao"                  # caminho relativo gravado em url_foto
EXTENSOES_PERMITIDAS = {"jpg", "jpeg", "png", "webp"}
# A Vercel recusa corpos de requisição acima de ~4,5 MB; ficamos abaixo disso.
MAX_UPLOAD_BYTES = 4 * 1024 * 1024

# Na Vercel, fotos precisam de armazenamento persistente.
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "").strip().lower() or "local"
if EM_VERCEL and STORAGE_BACKEND == "local":
    STORAGE_BACKEND = "firestore"
if STORAGE_BACKEND not in {"local", "firestore", "storage"}:
    raise RuntimeError("STORAGE_BACKEND deve ser local, firestore ou storage.")

FIREBASE_STORAGE_BUCKET = os.getenv("FIREBASE_STORAGE_BUCKET", "").strip()

# --- Regras de negócio ---------------------------------------------------------
PERIODICIDADES = {"diario": "Diário", "semanal": "Semanal", "quinzenal": "Quinzenal", "mensal": "Mensal"}
IDADE_MINIMA = 18   # Deurenberg e as faixas de gordura valem para adultos
IDADE_MAXIMA = 120
SENHA_MINIMA = 8
ADMIN_SETUP_TOKEN = os.getenv("ADMIN_SETUP_TOKEN", "").strip()

# --- Sessão / cookies -------------------------------------------------------------
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "1" if EM_PRODUCAO else "0") == "1"


def obter_secret_key() -> str:
    chave = os.getenv("SECRET_KEY", "").strip()
    if chave:
        if EM_PRODUCAO and len(chave) < 32:
            raise RuntimeError("SECRET_KEY deve ter ao menos 32 caracteres.")
        return chave
    if EM_PRODUCAO:
        raise RuntimeError("Defina a variável de ambiente SECRET_KEY no painel da hospedagem.")
    logging.warning("SECRET_KEY ausente: usando chave temporária (as sessões caem ao reiniciar).")
    return secrets.token_hex(32)
