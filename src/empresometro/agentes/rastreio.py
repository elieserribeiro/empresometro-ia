"""Rastreamento passo a passo de cada pergunta no Langfuse (opcional).

Com as chaves configuradas, cada pergunta vira um rastro no Langfuse: uma etapa por nó do fluxo
(proteger, interpretar, coletar, redigir, conferir) e, dentro delas, cada chamada ao modelo de
linguagem com o texto enviado, o texto recebido, os tokens e o tempo. Sem as chaves, nada é enviado
e o Empresômetro funciona igual. Uma falha do Langfuse nunca derruba a resposta.

O que sai da máquina quando o rastreamento está ligado: a pergunta, as perguntas anteriores da
conversa, os fatos entregues ao redator (indicadores e trechos de documentos públicos) e a análise.

Variáveis de ambiente (lidas pela biblioteca do Langfuse):
- LANGFUSE_PUBLIC_KEY e LANGFUSE_SECRET_KEY: as chaves do projeto;
- LANGFUSE_BASE_URL: https://cloud.langfuse.com (Europa, padrão) ou https://us.cloud.langfuse.com.
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import contextmanager

registrador = logging.getLogger(__name__)
NOME_DO_RASTRO = "pergunta"
_cliente = None
_falhou = False


def ativo() -> bool:
    """Verdadeiro quando as duas chaves estão configuradas (ou um cliente foi iniciado nos testes)."""
    return _cliente is not None or bool(
        os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def iniciar(**opcoes):
    """Cria o cliente do Langfuse uma única vez. As opções existem para os testes (exportador em memória)."""
    global _cliente, _falhou
    if _cliente is None and not _falhou:
        try:
            from langfuse import Langfuse

            _cliente = Langfuse(environment=os.environ.get("EMPRESOMETRO_AMBIENTE") or "local", **opcoes)
        except Exception:  # noqa: BLE001 - biblioteca ausente ou configuração inválida
            _falhou = True
            registrador.exception("Não foi possível iniciar o Langfuse; as perguntas não serão rastreadas.")
    return _cliente


def configuracao(origem: str, sessao: str | None = None) -> dict:
    """A configuração a passar para o fluxo (`grafo.invoke(..., config=...)`); vazia se o rastreamento está desligado."""
    if not ativo() or iniciar() is None:
        return {}
    try:
        from langfuse.langchain import CallbackHandler

        metadados = {"langfuse_tags": [origem]}
        if sessao:
            metadados["langfuse_session_id"] = sessao      # agrupa as perguntas de uma mesma conversa
        return {"callbacks": [CallbackHandler()], "run_name": NOME_DO_RASTRO, "metadata": metadados}
    except Exception:  # noqa: BLE001
        registrador.exception("Não foi possível preparar o rastreamento desta pergunta.")
        return {}


@contextmanager
def etapa(nome: str):
    """Marca uma sub-etapa dentro do nó em execução (por exemplo, "busca por significado").

    Com o rastreamento desligado não faz nada. Um erro do Langfuse ao abrir a etapa não interrompe o trabalho.
    """
    aberta = None
    if _cliente is not None:
        try:
            aberta = _cliente.start_as_current_observation(name=nome, as_type="span")
            aberta.__enter__()
        except Exception:  # noqa: BLE001
            aberta = None
    try:
        yield
    finally:
        if aberta is not None:
            try:
                aberta.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass


def identificador(configuracao_do_fluxo: dict) -> str | None:
    """O identificador do rastro da pergunta que acabou de passar pelo fluxo; None com o rastreamento desligado."""
    for anotador in configuracao_do_fluxo.get("callbacks", []):
        rastro = getattr(anotador, "last_trace_id", None)
        if rastro:
            return str(rastro)
    return None


_enderecos: dict = {}


def endereco_dos_rastros() -> str | None:
    """O começo do endereço de um rastro na tela do Langfuse (falta só o identificador); None se não der para saber.

    O endereço leva o código do projeto, que o Langfuse informa em uma consulta pela rede; a resposta fica
    guardada. Uma falha é tentada de novo só depois de cinco minutos, para não atrasar a área administrativa.
    """
    if not ativo() or iniciar() is None:
        return None
    agora = time.monotonic()
    if "base" in _enderecos or agora - _enderecos.get("falhou_em", -1e9) < 300:
        return _enderecos.get("base")
    try:
        exemplo = _cliente.get_trace_url(trace_id="0" * 32)
        if not exemplo:
            raise RuntimeError("o Langfuse não informou o projeto")
        _enderecos["base"] = exemplo.rsplit("/", 1)[0] + "/"
    except Exception:  # noqa: BLE001
        _enderecos["falhou_em"] = agora
        registrador.warning("Não foi possível obter o endereço dos rastros no Langfuse.")
    return _enderecos.get("base")


def enviar_pendentes() -> None:
    """Envia o que estiver na fila. Necessário em programas curtos (a linha de comando); a API envia sozinha."""
    if _cliente is not None:
        try:
            _cliente.flush()
        except Exception:  # noqa: BLE001
            registrador.exception("Não foi possível enviar os rastros ao Langfuse.")


def desligar() -> None:
    """Encerra o cliente (usado nos testes)."""
    global _cliente, _falhou
    if _cliente is not None:
        try:
            _cliente.shutdown()
        except Exception:  # noqa: BLE001
            pass
    _cliente, _falhou = None, False
    _enderecos.clear()
