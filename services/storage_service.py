"""Armazenamento das fotos corporais.

Em todos os modos o documento do histórico guarda o MESMO caminho relativo:
    uploads/evolucao/<user_id>/<historico_id>.<ext>
O que muda é onde os bytes ficam:
  local     -> arquivo em static/uploads/evolucao/<user_id>/ (desenvolvimento e Render)
  firestore -> coleção 'fotos' (sobrevive a reinícios; funciona na Vercel sem pagar)
  storage   -> Firebase Storage (exige plano Blaze)
"""
import io

from config import settings
from config.firebase_config import get_bucket, get_db
from utils.tempo import agora_str

_FORMATO = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def extensao_do_arquivo(nome: str) -> str:
    ext = nome.rsplit(".", 1)[-1].lower() if nome and "." in nome else ""
    if ext not in settings.EXTENSOES_PERMITIDAS:
        raise ValueError("Formato de foto inválido. Use JPG, JPEG, PNG ou WEBP.")
    return ext


def mimetype_de(caminho: str) -> str:
    return _MIME.get(caminho.rsplit(".", 1)[-1].lower(), "application/octet-stream")


def _processar(arquivo, formato: str, lado_max: int, qualidade: int) -> bytes:
    """Valida que é mesmo uma imagem, corrige a rotação, remove metadados (EXIF) e reduz o tamanho."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        arquivo.stream.seek(0)
        with Image.open(arquivo.stream) as img:
            if img.format not in ("JPEG", "PNG", "WEBP") or img.width * img.height > 25_000_000:
                raise ValueError("Imagem inválida ou grande demais.")
            img = ImageOps.exif_transpose(img)
            img = img.convert("RGB") if formato == "JPEG" else img.convert("RGBA" if "A" in img.mode else "RGB")
            img.thumbnail((lado_max, lado_max))
            saida = io.BytesIO()
            img.save(saida, format=formato, quality=qualidade)
            return saida.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("O arquivo enviado não é uma imagem válida.") from None


def salvar_foto(arquivo, user_id: str, historico_id: str, ext: str) -> str:
    """Grava a foto e devolve o caminho relativo (url_foto)."""
    backend = settings.STORAGE_BACKEND
    if backend == "firestore":
        ext = "jpg"  # documentos do Firestore têm limite de 1 MiB: sempre JPEG reduzido
        dados = b""
        for qualidade in (80, 70, 60, 50, 40):
            dados = _processar(arquivo, "JPEG", 1280, qualidade)
            if len(dados) <= 800_000:
                break
        else:
            raise ValueError("A foto é pesada demais. Envie uma imagem menor.")
    else:
        dados = _processar(arquivo, _FORMATO[ext], 1600, 85)

    url_relativa = f"{settings.UPLOAD_URL_PREFIX}/{user_id}/{historico_id}.{ext}"
    if backend == "local":
        pasta_usuario = settings.UPLOAD_BASE_DIR / user_id
        try:
            pasta_usuario.mkdir(parents=True, exist_ok=True)  # cria a subpasta do usuário se não existir
            (pasta_usuario / f"{historico_id}.{ext}").write_bytes(dados)
        except OSError:
            raise ValueError(
                "Este servidor não permite gravar arquivos em disco. Defina STORAGE_BACKEND=firestore."
            ) from None
    elif backend == "firestore":
        get_db().collection("fotos").document(historico_id).create(
            {"historico_id": historico_id, "user_id": user_id, "content_type": _MIME[ext],
             "dados": dados, "data_registro": agora_str()}
        )
    else:
        get_bucket().blob(url_relativa).upload_from_string(dados, content_type=_MIME[ext])
    return url_relativa


def ler_foto(url_relativa: str):
    """(bytes, mimetype) para os modos que não usam /static; None se não existir."""
    mime = mimetype_de(url_relativa)
    if settings.STORAGE_BACKEND == "firestore":
        historico_id = url_relativa.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        snap = get_db().collection("fotos").document(historico_id).get()
        if not snap.exists:
            return None
        foto = snap.to_dict()
        if foto.get("user_id") != url_relativa.split("/")[2]:
            return None
        return bytes(foto["dados"]), mime
    if settings.STORAGE_BACKEND == "storage":
        blob = get_bucket().blob(url_relativa)
        return (blob.download_as_bytes(), mime) if blob.exists() else None
    arquivo = settings.STATIC_DIR / url_relativa
    return (arquivo.read_bytes(), mime) if arquivo.is_file() else None


def remover_foto(url_relativa: str) -> None:
    """Limpeza best-effort quando o registro da medição falha depois do upload."""
    try:
        if settings.STORAGE_BACKEND == "local":
            (settings.STATIC_DIR / url_relativa).unlink(missing_ok=True)
        elif settings.STORAGE_BACKEND == "firestore":
            get_db().collection("fotos").document(url_relativa.rsplit("/", 1)[-1].rsplit(".", 1)[0]).delete()
        else:
            get_bucket().blob(url_relativa).delete()
    except Exception:
        pass
