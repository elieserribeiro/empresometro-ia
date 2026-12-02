"""Acesso ao modelo de linguagem, com o provedor escolhido por configuração.

Variáveis de ambiente:
- EMPRESOMETRO_LLM_PROVEDOR: 'openai' (padrão) ou 'anthropic';
- EMPRESOMETRO_LLM_MODELO: nome do modelo; por padrão, o modelo pequeno de cada provedor;
- OPENAI_API_KEY ou ANTHROPIC_API_KEY: a chave, lida pela biblioteca do provedor.

Os agentes usam só os dois métodos abaixo, o que permite trocar o provedor e testar sem rede.
"""

from __future__ import annotations

import contextvars
import os
from typing import Protocol, TypeVar

from pydantic import BaseModel

MODELOS_PADRAO = {"openai": "gpt-6-luna", "anthropic": "claude-haiku-5-5"}
CHAVES = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
T = TypeVar("T", bound=BaseModel)


class ModeloIndisponivel(RuntimeError):
    """Falta a chave de API ou a biblioteca do provedor."""


class Modelo(Protocol):
    nome: str
    uso: dict

    def estruturado(self, esquema: type[T], sistema: str, usuario: str) -> T: ...

    def texto(self, sistema: str, usuario: str) -> str: ...


class ModeloLangChain:
    """Modelo de chat do LangChain, com contagem de chamadas e tokens."""

    def __init__(self, provedor: str | None = None, modelo: str | None = None, max_tokens: int = 1500):
        provedor = (provedor or os.environ.get("EMPRESOMETRO_LLM_PROVEDOR") or "openai").lower()
        if provedor not in MODELOS_PADRAO:
            raise ModeloIndisponivel(f"Provedor desconhecido: {provedor}. Use 'openai' ou 'anthropic'.")
        if not os.environ.get(CHAVES[provedor]):
            raise ModeloIndisponivel(
                f"Defina EMPRESOMETRO_{CHAVES[provedor]} no arquivo .env para usar o modelo de linguagem ({provedor}).")
        modelo = modelo or os.environ.get("EMPRESOMETRO_LLM_MODELO") or MODELOS_PADRAO[provedor]
        try:
            if provedor == "openai":
                from langchain_openai import ChatOpenAI

                self._chat = ChatOpenAI(model=modelo, max_tokens=max_tokens, timeout=60, max_retries=2)
            else:
                from langchain_anthropic import ChatAnthropic

                self._chat = ChatAnthropic(model=modelo, max_tokens=max_tokens, timeout=60, max_retries=2)
        except ImportError as erro:
            raise ModeloIndisponivel(f"Biblioteca do provedor {provedor} não instalada.") from erro
        self.nome = f"{provedor}/{modelo}"
        self.uso = {"chamadas": 0, "tokens_entrada": 0, "tokens_saida": 0}

    def _contar(self, mensagem) -> None:
        self.uso["chamadas"] += 1
        medida = getattr(mensagem, "usage_metadata", None) or {}
        self.uso["tokens_entrada"] += medida.get("input_tokens", 0)
        self.uso["tokens_saida"] += medida.get("output_tokens", 0)

    def estruturado(self, esquema: type[T], sistema: str, usuario: str) -> T:
        saida = self._estruturar(self._chat.with_structured_output(esquema, include_raw=True),
                                 [("system", sistema), ("human", usuario)])
        self._contar(saida.get("raw"))
        if saida.get("parsed") is None:
            raise ValueError(f"O modelo não devolveu a estrutura esperada: {saida.get('parsing_error')}")
        return saida["parsed"]

    @staticmethod
    def _estruturar(cadeia, mensagens) -> dict:
        """Chama o modelo e converte a resposta na estrutura pedida.

        A cadeia do LangChain faz isso em vários passos internos (RunnableSequence, RunnableParallel...),
        e cada um apareceria como uma etapa no rastreamento. Aqui a chamada ao modelo é feita à parte,
        e só ela é rastreada; a conversão roda fora do rastreamento. Se a biblioteca mudar de formato,
        vale a chamada comum.
        """
        try:
            chamada, conversao = cadeia.steps[0].steps__["raw"], cadeia.steps[1]
        except (AttributeError, IndexError, KeyError, TypeError):
            return cadeia.invoke(mensagens)
        bruto = chamada.invoke(mensagens)
        # Um contexto novo não herda os rastreadores da chamada em curso.
        return contextvars.Context().run(conversao.invoke, {"raw": bruto})

    def texto(self, sistema: str, usuario: str) -> str:
        mensagem = self._chat.invoke([("system", sistema), ("human", usuario)])
        self._contar(mensagem)
        conteudo = mensagem.content
        if isinstance(conteudo, list):  # alguns provedores devolvem blocos
            conteudo = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in conteudo)
        return conteudo.strip()
