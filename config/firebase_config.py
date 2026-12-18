"""Inicialização do firebase-admin.

Credenciais, em ordem de prioridade:
  1. FIREBASE_CREDENTIALS_JSON  -> conteúdo do JSON da conta de serviço (ou o mesmo JSON em base64).
                                   É o modo usado na Vercel e no Render.
  2. GOOGLE_APPLICATION_CREDENTIALS ou ./firebase_credentials.json -> arquivo local (desenvolvimento).
A inicialização é preguiçosa: importar o módulo não exige credenciais.
"""
import base64
import json
import os
from threading import RLock

from config import settings

try:  # usado para criação atômica de documentos
    from google.api_core.exceptions import AlreadyExists
except ImportError:  # ambiente sem as bibliotecas do Google (ex.: testes)
    class AlreadyExists(Exception):
        pass

_db = None
_db_lock = RLock()


class ConfiguracaoFirebaseInvalida(RuntimeError):
    """A mensagem contém apenas a etapa, nunca partes da credencial."""


def _decodificar(bruto):
    valor = bruto.strip().lstrip("\ufeff").strip()
    # Aceitar também o formato copiado de uma linha do .env.
    if valor.startswith("FIREBASE_CREDENTIALS_JSON="):
        valor = valor.partition("=")[2].strip()
    if len(valor) >= 2 and valor[0] == valor[-1] == "'":
        valor = valor[1:-1].strip()
    try:
        if valor.startswith('"') and valor.endswith('"'):
            try:
                valor = json.loads(valor)
            except json.JSONDecodeError:
                valor = valor[1:-1]
            valor = valor.strip()
        if not valor.startswith("{"):
            valor = base64.b64decode("".join(valor.split()), validate=True).decode("utf-8-sig")
        dados = json.loads(valor, strict=False)
    except (ValueError, RecursionError):
        raise ConfiguracaoFirebaseInvalida("formato_json") from None
    if not isinstance(dados, dict) or not dados.get("project_id"):
        raise ConfiguracaoFirebaseInvalida("projeto_ausente")
    chave = dados.get("private_key")
    if isinstance(chave, str):
        dados["private_key"] = chave.replace("\\r\\n", "\n").replace("\\n", "\n")
    return dados


def _carregar_credenciais():
    from firebase_admin import credentials

    bruto = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()
    if not bruto:
        if settings.EM_VERCEL:
            raise ConfiguracaoFirebaseInvalida("variavel_ausente")
        caminho = settings.BASE_DIR / (os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or "firebase_credentials.json")
        try:
            bruto = caminho.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            raise ConfiguracaoFirebaseInvalida("arquivo_indisponivel") from None
    dados = _decodificar(bruto)
    try:
        return credentials.Certificate(dados)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ConfiguracaoFirebaseInvalida("certificado_invalido") from None


def get_db():
    global _db
    if _db is not None:
        return _db
    # Só uma thread pode criar o aplicativo e o cliente por processo.
    with _db_lock:
        if _db is None:
            import firebase_admin
            from firebase_admin import firestore

            try:
                app = firebase_admin.get_app()
            except ValueError:
                opcoes = {"storageBucket": settings.FIREBASE_STORAGE_BUCKET} if settings.FIREBASE_STORAGE_BUCKET else None
                credencial = _carregar_credenciais()
                try:
                    app = firebase_admin.initialize_app(credencial, opcoes)
                except ValueError as erro:
                    # Outro módulo pode ter criado o app padrão nesse intervalo.
                    # Se ele não existir, mantenha o erro original (credenciais etc.).
                    try:
                        app = firebase_admin.get_app()
                    except ValueError:
                        raise erro
            _db = firestore.client(app=app)
        return _db


def set_db(db) -> None:
    """Permite injetar um banco falso nos testes."""
    global _db
    with _db_lock:
        _db = db


def get_bucket():
    from firebase_admin import storage

    get_db()
    if not settings.FIREBASE_STORAGE_BUCKET:
        raise RuntimeError("Defina FIREBASE_STORAGE_BUCKET para usar STORAGE_BACKEND=storage.")
    return storage.bucket()


def executar_transacao(operacao):
    db = get_db()
    if hasattr(db, "executar_transacao"):
        return db.executar_transacao(operacao)
    from google.cloud import firestore
    return firestore.transactional(operacao)(db.transaction())
