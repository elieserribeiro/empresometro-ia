"""Conversa do painel com a API. O painel não acessa o banco nem o modelo de linguagem: só a API."""

from __future__ import annotations

import os

import httpx

URL_PADRAO = "http://api:8000"
MAXIMO_DE_ANTERIORES = 3  # perguntas anteriores enviadas como contexto
TEMPO_MAXIMO = 120  # segundos; a primeira pergunta espera o modelo de embeddings carregar


class ApiIndisponivel(RuntimeError):
    """A API não respondeu ou recusou o pedido. A mensagem é mostrada ao usuário."""


def url_da_api() -> str:
    return os.environ.get("EMPRESOMETRO_API_URL", URL_PADRAO).rstrip("/")


def perguntar(pergunta: str, anteriores: list[dict] | None = None, url: str | None = None,
              sessao: str | None = None) -> dict:
    """Envia a pergunta para POST /v1/query e devolve a resposta (o contrato `Resposta`) como dicionário.

    `anteriores` são as últimas perguntas da conversa ({"pergunta", "titulo"}), para perguntas de continuação.
    """
    corpo = {"pergunta": pergunta, "anteriores": [
        {"pergunta": a["pergunta"][:500], "titulo": (a.get("titulo") or "")[:200]} for a in (anteriores or [])[-5:]]}
    if sessao:
        corpo["sessao"] = sessao
    try:
        resposta = httpx.post(f"{url or url_da_api()}/v1/query", json=corpo, timeout=TEMPO_MAXIMO)
    except httpx.TimeoutException as erro:
        raise ApiIndisponivel("A resposta demorou mais do que o esperado. Tente de novo em instantes.") from erro
    except httpx.HTTPError as erro:
        raise ApiIndisponivel("Não foi possível falar com a API. Ela pode estar iniciando; tente de novo em "
                              "um minuto.") from erro
    if resposta.status_code == 422:
        raise ApiIndisponivel("A pergunta precisa ter entre 3 e 500 caracteres.")
    if resposta.status_code != 200:
        try:
            detalhe = resposta.json().get("detail")
        except ValueError:
            detalhe = None
        raise ApiIndisponivel(str(detalhe) if detalhe else f"A API respondeu com o código {resposta.status_code}.")
    return resposta.json()


def conceitos(url: str | None = None) -> list[dict]:
    """Resultado de GET /v1/glossary: os conceitos explicados. Lista vazia se a API não respondeu."""
    try:
        resposta = httpx.get(f"{url or url_da_api()}/v1/glossary", timeout=10)
        return resposta.json() if resposta.status_code == 200 else []
    except (httpx.HTTPError, ValueError):
        return []


def situacao(url: str | None = None) -> dict | None:
    """Resultado de GET /health, ou None se a API não respondeu."""
    try:
        resposta = httpx.get(f"{url or url_da_api()}/health", timeout=5)
        return resposta.json() if resposta.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None


class SenhaRecusada(ApiIndisponivel):
    """A API não aceitou a senha da área administrativa."""


def administracao(recurso: str, senha: str, url: str | None = None, **parametros) -> dict | list:
    """Consulta uma rota da área administrativa: "uso", "perguntas", "bases" ou "avaliacoes".

    A senha segue no cabeçalho X-Admin-Senha e não é guardada fora da sessão do navegador.
    """
    try:
        senha.encode("ascii")
    except UnicodeEncodeError as erro:
        # Um cabeçalho HTTP não leva acentos nem outros caracteres especiais.
        raise SenhaRecusada("A senha tem acento ou caractere especial.") from erro
    try:
        resposta = httpx.get(f"{url or url_da_api()}/v1/admin/{recurso}", params=parametros,
                             headers={"X-Admin-Senha": senha}, timeout=30)
    except httpx.HTTPError as erro:
        raise ApiIndisponivel("Não foi possível falar com a API. Ela pode estar iniciando; tente de novo em "
                              "um minuto.") from erro
    if resposta.status_code == 401:
        raise SenhaRecusada("Senha incorreta.")
    if resposta.status_code != 200:
        try:
            detalhe = resposta.json().get("detail")
        except (ValueError, AttributeError):
            detalhe = None
        raise ApiIndisponivel(str(detalhe) if detalhe else f"A API respondeu com o código {resposta.status_code}.")
    return resposta.json()

