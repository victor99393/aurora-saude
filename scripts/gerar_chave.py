"""Imprime uma SECRET_KEY aleatória para colar no .env ou no painel da hospedagem."""
import secrets

print(secrets.token_hex(32))
