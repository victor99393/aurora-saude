"""Aplicação Flask e configuração dos recursos compartilhados entre as páginas."""
import hmac
import secrets
from datetime import timedelta

from flask import Flask, abort, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from config import settings
from routes import registrar_blueprints


def token_formulario():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)
    return session["csrf_token"]


def validar_requisicao():
    arquivo = (request.view_args or {}).get("filename", "")
    primeiro_diretorio = arquivo.replace("\\", "/").split("/")[0]
    if request.endpoint == "static" and primeiro_diretorio == "uploads":
        abort(404)
    if request.method != "POST":
        return None
    esperado = session.get("csrf_token", "")
    recebido = request.form.get("csrf_token", "")
    if not esperado or not hmac.compare_digest(esperado, recebido):
        abort(400, description="Formulário expirado ou inválido. Recarregue a página e tente de novo.")


def contexto_global():
    return {
        "csrf_token": token_formulario,
        "foto_url": lambda caminho: url_for("user.midia", caminho=caminho),
        "PERIODICIDADES": settings.PERIODICIDADES,
        "logado": bool(session.get("user_id")),
        "sessao_nome": session.get("nome", ""),
        "sessao_role": session.get("role", ""),
    }


def cabecalhos_resposta(resposta):
    if request.endpoint != "static":
        resposta.headers["Cache-Control"] = "no-store"
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    return resposta


def configurar_erros(app):
    from config.firebase_config import ConfiguracaoFirebaseInvalida
    from google.api_core.exceptions import GoogleAPIError
    from google.auth.exceptions import GoogleAuthError

    @app.errorhandler(ConfiguracaoFirebaseInvalida)
    @app.errorhandler(GoogleAPIError)
    @app.errorhandler(GoogleAuthError)
    def falha_firebase(erro):
        motivo = str(erro) if isinstance(erro, ConfiguracaoFirebaseInvalida) else type(erro).__name__
        app.logger.error("Firebase indisponível em %s (%s)", request.endpoint, motivo)
        return render_template("erro.html", codigo=503, titulo="Serviço indisponível",
                               mensagem="Não foi possível acessar o serviço. Tente novamente em instantes."), 503

    mensagens = {
        400: ("Requisição inválida", "Requisição inválida."),
        403: ("Acesso Negado", "Permissão insuficiente: esta área é restrita a administradores."),
        404: ("Página não encontrada", "O endereço não existe ou foi removido."),
        413: ("Arquivo grande demais", f"O envio deve ter no máximo {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB."),
        500: ("Erro interno", "Algo deu errado. Tente novamente em instantes."),
    }

    def construir_pagina(codigo):
        def exibir(erro):
            titulo, mensagem = mensagens[codigo]
            if codigo == 400:
                mensagem = getattr(erro, "description", mensagem)
            return render_template("erro.html", codigo=codigo, titulo=titulo, mensagem=mensagem), codigo
        return exibir

    for codigo in mensagens:
        app.register_error_handler(codigo, construir_pagina(codigo))


def create_app() -> Flask:
    aplicativo = Flask(__name__)
    aplicativo.config.from_mapping(
        SECRET_KEY=settings.obter_secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=settings.COOKIE_SECURE,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=settings.MAX_UPLOAD_BYTES,
    )
    if settings.EM_PRODUCAO:
        aplicativo.wsgi_app = ProxyFix(aplicativo.wsgi_app, x_for=1, x_proto=1, x_host=1)
    aplicativo.before_request(validar_requisicao)
    aplicativo.context_processor(contexto_global)
    aplicativo.after_request(cabecalhos_resposta)
    registrar_blueprints(aplicativo)
    configurar_erros(aplicativo)
    return aplicativo


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
