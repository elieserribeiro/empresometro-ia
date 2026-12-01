"""Auditoria determinística da análise escrita pelo modelo de linguagem.

Confere três coisas, sem usar o modelo:
- toda citação [F1], [D2]... aponta para uma fonte que foi realmente entregue;
- todo número do texto existe nos fatos entregues (indicadores formatados ou trechos);
- o texto não recomenda investimento nem repete as instruções do sistema (ver `protecao.py`).
"""

from __future__ import annotations

import re

from .contratos import Auditoria
from .protecao import verificar_analise

CITACAO = re.compile(r"\[([FD]\d+)\]")
NUMERO = re.compile(r"\d[\d.]*(?:,\d+)?")


def _numeros(texto: str) -> set[str]:
    """Números do texto em forma comparável: sem separador de milhar, vírgula decimal mantida."""
    achados = set()
    for bruto in NUMERO.findall(CITACAO.sub(" ", texto)):
        numero = bruto.rstrip(".").replace(".", "")
        if numero:
            achados.add(numero)
    return achados


def auditar(analise: str, fatos: str, fontes_validas: set[str], tentativas: int) -> Auditoria:
    citadas = set(CITACAO.findall(analise))
    invalidas = sorted(citadas - fontes_validas)
    permitidos = _numeros(fatos)
    nao_conferidos = sorted(
        n for n in _numeros(analise)
        # Números de um dígito (enumerações, "3 anos") não são conferidos.
        if n not in permitidos and len(n.replace(",", "")) > 1
    )
    sem_citacao = not citadas
    indevido = verificar_analise(analise)
    return Auditoria(
        aprovada=not invalidas and not nao_conferidos and not sem_citacao and not indevido, tentativas=tentativas,
        conteudo_indevido=indevido,
        citacoes_invalidas=invalidas + (["nenhuma citação no texto"] if sem_citacao else []),
        numeros_nao_conferidos=nao_conferidos,
    )
