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
from pathlib import Path
from threading import RLock

from config import settings

try:  # usado para criação atômica de documentos
    from google.api_core.exceptions import AlreadyExists
except ImportError:  # ambiente sem as bibliotecas do Google (ex.: testes)
    class AlreadyExists(Exception):
        pass

_db = None
_db_lock = RLock()


def _carregar_credenciais():
    from firebase_admin import credentials

    bruto = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()
    if bruto:
        if not bruto.startswith("{"):
            bruto = base64.b64decode(bruto).decode("utf-8")
        # strict=False tolera quebras de linha reais coladas dentro da private_key
        return credentials.Certificate(json.loads(bruto, strict=False))
    caminho = Path(os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or "firebase_credentials.json")
    if not caminho.is_absolute():
        caminho = settings.BASE_DIR / caminho
    if caminho.exists():
        return credentials.Certificate(str(caminho))
    raise RuntimeError(
        "Credenciais do Firebase não encontradas. Defina FIREBASE_CREDENTIALS_JSON "
        "ou salve a chave em firebase_credentials.json."
    )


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
                try:
                    app = firebase_admin.initialize_app(_carregar_credenciais(), opcoes)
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
