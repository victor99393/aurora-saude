"""Coleções 'historico_medidas' e 'metas' (nível raiz, ligadas por user_id).

Para evitar índice composto no Firestore, as consultas usam só .where('user_id', '==', ...)
e a ordenação é feita em Python.
"""
import secrets
from uuid import uuid4

from config import settings
from config.firebase_config import get_db
from utils import validacao
from utils.tempo import agora, agora_str, formatar_br


def _historico():
    return get_db().collection("historico_medidas")


def _metas():
    return get_db().collection("metas")


# --- Histórico de medidas ----------------------------------------------------------------
def novo_historico_id(user_id: str) -> str:
    """hist_<user_id>_<AAAAMMDDHHMMSS>_<sufixo>. O sufixo aleatório torna a URL da foto imprevisível."""
    return f"hist_{user_id}_{agora().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(3)}"


def registrar_medicao(user_id, historico_id, metricas, periodicidade, url_foto, observacoes) -> dict:
    if periodicidade not in settings.PERIODICIDADES:
        raise ValueError("Periodicidade inválida.")
    doc = {
        "historico_id": historico_id, "user_id": user_id,
        "peso": metricas["peso"], "altura": metricas["altura"],
        "imc": metricas["imc"], "classificacao_imc": metricas["classificacao_imc"],
        "percentual_gordura": metricas["percentual_gordura"],
        "classificacao_gordura": metricas["classificacao_gordura"],
        "periodicidade": periodicidade, "url_foto": url_foto,
        "observacoes": (observacoes or "").strip()[:300],
        "data_registro": agora_str(),
    }
    _historico().document(historico_id).create(doc)
    return doc


def listar_historico(user_id: str) -> list[dict]:
    registros = [s.to_dict() for s in _historico().where("user_id", "==", user_id).stream()]
    return sorted(registros, key=lambda x: x["data_registro"])  # mais antigo -> mais recente


def contar_registros() -> int:
    try:
        return int(_historico().count().get()[0][0].value)
    except Exception:
        return len(list(_historico().stream()))


# --- Metas ---------------------------------------------------------------------------------
def _valor_atual(tipo, registros):
    campo = "peso" if tipo == "peso" else "percentual_gordura"
    for r in reversed(registros):
        if r.get(campo) is not None:
            return r[campo]
    return None


def criar_meta(user_id, form, registros) -> dict:
    tipo = form.get("tipo")
    if tipo not in ("peso", "gordura"):
        raise ValueError("Tipo da meta inválido.")
    prazo = (form.get("prazo") or "").strip()
    if prazo:
        try:
            from datetime import datetime
            datetime.strptime(prazo, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Prazo inválido.") from None
    meta_id = "meta_" + uuid4().hex[:10]
    # valor_inicial: ponto de partida usado para calcular o % de progresso
    inicial = _valor_atual(tipo, registros)
    doc = {
        "meta_id": meta_id, "user_id": user_id,
        "titulo": validacao.texto(form.get("titulo"), "Meta"),
        "tipo": tipo,
        "valor_alvo": validacao.numero(form.get("valor_alvo"), 1, 500, "Valor alvo"),
        "valor_inicial": inicial,
        "prazo": prazo or None, "concluida": False, "data_criacao": agora_str(),
    }
    _metas().document(meta_id).create(doc)
    return doc


def listar_metas(user_id: str) -> list[dict]:
    metas = [s.to_dict() for s in _metas().where("user_id", "==", user_id).stream()]
    return sorted(metas, key=lambda m: m["data_criacao"])


def _meta_do_usuario(user_id, meta_id):
    snap = _metas().document(meta_id).get()
    meta = snap.to_dict() if snap.exists else None
    if not meta or meta.get("user_id") != user_id:
        raise ValueError("Meta não encontrada.")
    return meta


def alternar_meta(user_id, meta_id) -> None:
    meta = _meta_do_usuario(user_id, meta_id)
    _metas().document(meta_id).update({"concluida": not meta.get("concluida", False)})


def excluir_meta(user_id, meta_id) -> None:
    _meta_do_usuario(user_id, meta_id)
    _metas().document(meta_id).delete()


def progresso_meta(meta: dict, registros: list[dict]) -> int:
    """0-100: quanto do caminho entre o valor inicial e o alvo já foi percorrido."""
    if meta.get("concluida"):
        return 100
    atual = _valor_atual(meta.get("tipo"), registros)
    inicial = meta.get("valor_inicial")
    if inicial is None and registros:  # meta criada antes da 1ª medição
        campo = "peso" if meta.get("tipo") == "peso" else "percentual_gordura"
        inicial = next((r[campo] for r in registros if r.get(campo) is not None), None)
    alvo = meta["valor_alvo"]
    if atual is None or inicial is None or inicial == alvo:
        return 0
    return max(0, min(100, round((inicial - atual) / (inicial - alvo) * 100)))


def metas_com_progresso(metas, registros) -> list[dict]:
    return [{**m, "progresso": progresso_meta(m, registros),
             "prazo_br": formatar_br(m["prazo"]) if m.get("prazo") else ""} for m in metas]


def dados_grafico(registros, metas) -> dict:
    """Estrutura JSON consumida por static/js/charts.js."""
    return {
        "registros": [{"data": formatar_br(r["data_registro"]), "periodicidade": r["periodicidade"],
                       "peso": r["peso"], "gordura": r["percentual_gordura"]} for r in registros],
        "metas": [{"titulo": m["titulo"], "tipo": m.get("tipo", "gordura"), "valor_alvo": m["valor_alvo"]}
                  for m in metas if not m.get("concluida")],
    }
