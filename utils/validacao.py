"""Conversão e validação de campos de formulário."""
import math


def numero(valor, minimo: float, maximo: float, nome: str) -> float:
    """Aceita '70.5' e '70,5'. Rejeita NaN/infinito e valores fora da faixa."""
    if isinstance(valor, bool):
        raise ValueError(f"{nome}: valor inválido.")
    try:
        n = float(str(valor).strip().replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError(f"{nome}: informe um número.") from None
    if not math.isfinite(n) or not minimo <= n <= maximo:
        raise ValueError(f"{nome}: informe um valor entre {minimo:g} e {maximo:g}.")
    return n


def inteiro(valor, minimo: int, maximo: int, nome: str) -> int:
    n = numero(valor, minimo, maximo, nome)
    if n != int(n):
        raise ValueError(f"{nome}: informe um número inteiro.")
    return int(n)


def texto(valor, nome: str, maximo: int = 120) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{nome}: campo obrigatório.")
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError(f"{nome}: use no máximo {maximo} caracteres.")
    return valor


def sexo(valor) -> int:
    """1 = masculino, 0 = feminino (convenção da fórmula de Deurenberg)."""
    v = str(valor).strip().upper()
    if v in ("1", "M"):
        return 1
    if v in ("0", "F"):
        return 0
    raise ValueError("Sexo: selecione Masculino ou Feminino.")
