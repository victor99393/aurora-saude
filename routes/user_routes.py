"""Rotas @login_required: /dashboard, /perfil, /historico/novo, /metas e mídia das fotos."""
import re

from flask import (Blueprint, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)

from config import settings
from services import auth_service, saude_service, storage_service, tracking_service
from utils import validacao
from utils.decorators import login_required
from utils.tempo import formatar_br

user_bp = Blueprint("user", __name__)
_CAMINHO_FOTO = re.compile(
    r"^uploads/evolucao/(?P<uid>usr-[0-9a-f]{16})/hist_[A-Za-z0-9_\-]+\.(jpg|jpeg|png|webp)$")


def _voltar():
    return redirect(url_for("user.dashboard"))


@user_bp.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", **_contexto_painel(g.usuario))


def _contexto_painel(usuario):
    uid = usuario["user_id"]
    registros = tracking_service.listar_historico(uid)
    metas = tracking_service.metas_com_progresso(tracking_service.listar_metas(uid), registros)
    timeline = []
    for registro in reversed(registros):
        periodo = registro["periodicidade"]
        timeline.append(dict(registro, data_br=formatar_br(registro["data_registro"]),
                             periodicidade_nome=settings.PERIODICIDADES.get(periodo, periodo)))
    return dict(usuario=auth_service.usuario_publico(usuario), timeline=timeline,
                ultimo=registros[-1] if registros else None,
                peso_ideal=saude_service.peso_ideal(usuario["altura"]), metas=metas,
                dados_grafico=tracking_service.dados_grafico(registros, metas))


@user_bp.post("/historico/novo")
@login_required
def historico_novo():
    usuario = g.usuario
    url_foto = None
    try:
        peso = validacao.numero(request.form.get("peso"), 20, 500, "Peso (kg)")
        periodicidade = request.form.get("periodicidade", "")
        if periodicidade not in settings.PERIODICIDADES:
            raise ValueError("Selecione a periodicidade.")
        arquivo = request.files.get("foto")
        if not arquivo or not arquivo.filename:
            raise ValueError("A foto corporal é obrigatória em cada medição.")
        ext = storage_service.extensao_do_arquivo(arquivo.filename)
        metricas = saude_service.calcular_metricas(peso, usuario["altura"], usuario["idade"], usuario["sexo"])
        historico_id = tracking_service.novo_historico_id(usuario["user_id"])
        url_foto = storage_service.salvar_foto(arquivo, usuario["user_id"], historico_id, ext)
        tracking_service.registrar_medicao(usuario["user_id"], historico_id, metricas, periodicidade,
                                           url_foto, request.form.get("observacoes"))
        flash("Medição e foto salvas com sucesso.", "success")
    except ValueError as erro:
        flash(str(erro), "error")
    except Exception:
        if url_foto:
            storage_service.remover_foto(url_foto)
        raise
    return _voltar()


@user_bp.post("/metas")
@login_required
def metas_nova():
    try:
        registros = tracking_service.listar_historico(g.usuario["user_id"])
        tracking_service.criar_meta(g.usuario["user_id"], request.form, registros)
        flash("Meta adicionada.", "success")
    except ValueError as erro:
        flash(str(erro), "error")
    return _voltar()


@user_bp.post("/metas/<meta_id>/alternar")
@login_required
def metas_alternar(meta_id):
    try:
        tracking_service.alternar_meta(g.usuario["user_id"], meta_id)
    except ValueError as erro:
        flash(str(erro), "error")
    return _voltar()


@user_bp.post("/metas/<meta_id>/excluir")
@login_required
def metas_excluir(meta_id):
    try:
        tracking_service.excluir_meta(g.usuario["user_id"], meta_id)
        flash("Meta removida.", "success")
    except ValueError as erro:
        flash(str(erro), "error")
    return _voltar()


@user_bp.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    if request.method == "POST":
        try:
            auth_service.atualizar_perfil(g.usuario["user_id"], request.form)
            flash("Perfil atualizado.", "success")
        except ValueError as erro:
            flash(str(erro), "error")
        return redirect(url_for("user.perfil"))
    return render_template("profile.html", usuario=auth_service.usuario_publico(g.usuario),
                           membro_desde=formatar_br(g.usuario.get("data_cadastro", "")),
                           dono=auth_service.eh_dono(g.usuario["user_id"]))


@user_bp.post("/perfil/desativar")
@login_required
def perfil_desativar():
    """Soft delete: ativo = False + session.clear()."""
    try:
        auth_service.desativar_conta(g.usuario["user_id"])
    except ValueError as erro:
        flash(str(erro), "error")
        return redirect(url_for("user.perfil"))
    session.clear()
    flash("Conta desativada. Para reativá-la, procure um administrador.", "success")
    return redirect(url_for("public.index"))


@user_bp.get("/midia/<path:caminho>")
@login_required
def midia(caminho):
    """Entrega fotos guardadas no Firestore/Storage (no modo local elas saem de /static)."""
    m = _CAMINHO_FOTO.fullmatch(caminho)
    if not m:
        abort(404)
    if m.group("uid") != g.usuario["user_id"]:
        abort(403)
    foto = storage_service.ler_foto(caminho)
    if not foto:
        abort(404)
    dados, mime = foto
    return Response(dados, mimetype=mime, headers={"Cache-Control": "private, no-store"})
