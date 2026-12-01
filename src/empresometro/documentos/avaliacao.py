"""Avaliação da recuperação: mede se a busca encontra os documentos certos.

Cada pergunta do conjunto de referência traz as chaves dos documentos que a respondem.
A busca acerta quando ao menos um deles aparece entre os k primeiros trechos devolvidos.

Para cada pergunta, as listas por palavras e por significado são calculadas uma vez, com o
maior número de candidatos pedido, e depois combinadas em cada configuração (só palavras,
só significado e várias regulagens da busca híbrida). Assim todas as comparações usam
exatamente os mesmos candidatos, e testar uma regulagem nova não custa outra busca.

Medidas (todas por pergunta e depois em média):
- Recall@k: 1 se algum documento relevante está entre os k primeiros, 0 se não;
- MRR@10: 1 / posição do primeiro relevante, ou 0 se ele não aparece entre os 10 primeiros.
"""

from __future__ import annotations

import copy
import csv
import datetime as dt
import json
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import psycopg

from .busca import (
    CANDIDATOS, CONSTANTE_RRF, PESO_TITULO, PESOS, Filtros, Resultado, anos_da_consulta, buscar_por_titulo,
    buscar_textual, buscar_vetorial, fundir, reduzir_repeticoes,
)

CORTES = (1, 3, 5, 10)
PROFUNDIDADE = 10


@dataclass(frozen=True)
class Configuracao:
    """Uma forma de combinar as listas. `modo` é 'textual', 'vetorial' ou 'hibrida'."""

    modo: str
    candidatos: int = CANDIDATOS
    constante: int = CONSTANTE_RRF
    peso_vetorial: float = PESOS[1]
    peso_titulo: float = 0.0          # 0 desliga a lista de trechos encontrados pelo título do documento

    @property
    def nome(self) -> str:
        if self.modo == "textual":
            return "Por palavras"
        if self.modo == "vetorial":
            return "Por significado"
        peso = f", significado ×{self.peso_vetorial:g}" if self.peso_vetorial != 1 else ""
        titulo = f", título ×{self.peso_titulo:g}" if self.peso_titulo else ""
        return f"Híbrida ({self.candidatos} candidatos, constante {self.constante}{peso}{titulo})"


def configuracoes_padrao(candidatos: int = CANDIDATOS, constante: int = CONSTANTE_RRF) -> list[Configuracao]:
    return [Configuracao("textual", candidatos), Configuracao("vetorial", candidatos),
            Configuracao("hibrida", candidatos, constante, PESOS[1]),
            Configuracao("hibrida", candidatos, constante, PESOS[1], PESO_TITULO)]


def grade_de_configuracoes() -> list[Configuracao]:
    """Regulagens comparadas na mesma rodada: as duas buscas isoladas e a híbrida com pesos do título.

    A grade anterior (candidatos, constante e peso do significado) foi medida em 29/11/2026
    e resultou nos valores atuais de CANDIDATOS, CONSTANTE_RRF e PESOS.
    """
    grade = [Configuracao("textual", CANDIDATOS), Configuracao("vetorial", CANDIDATOS)]
    for peso_titulo in (0.0, 0.5, 1.0, 2.0):
        grade.append(Configuracao("hibrida", CANDIDATOS, CONSTANTE_RRF, PESOS[1], peso_titulo))
    return grade


@dataclass
class Pergunta:
    id: str
    companhia: str
    cd_cvm: int
    tipo: str
    pergunta: str
    criterio: str
    relevantes: set[str]                     # gabarito completo: critério original mais acréscimos revisados
    originais: set[str] = field(default_factory=set)   # só os do critério original
    acrescimos: dict[str, str] = field(default_factory=dict)  # chave -> justificativa


@dataclass
class Resposta:
    pergunta: Pergunta
    modo: str                                # nome da configuração
    posicao: int | None                      # posição do primeiro documento relevante (1 = primeiro)
    segundos: float
    primeiros: list[Resultado] = field(default_factory=list)
    posicao_original: int | None = None      # o mesmo, contando só o gabarito original

    def acertou(self, k: int) -> bool:
        return self.posicao is not None and self.posicao <= k


def carregar_conjunto(caminho: str | Path) -> list[Pergunta]:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    perguntas = []
    for p in dados["perguntas"]:
        acrescimos = {a["chave"]: a["justificativa"] for a in p.get("acrescimos", [])}
        originais = set(p["relevantes"])
        perguntas.append(Pergunta(p["id"], p["companhia"], int(p["cd_cvm"]), p["tipo"], p["pergunta"], p["criterio"],
                                  originais | set(acrescimos), originais, acrescimos))
    if len({p.id for p in perguntas}) != len(perguntas):
        raise ValueError("O conjunto tem identificadores de pergunta repetidos.")
    vazias = [p.id for p in perguntas if not p.relevantes]
    if vazias:
        raise ValueError(f"Perguntas sem documentos relevantes: {', '.join(vazias)}")
    return perguntas


def posicao_do_primeiro_relevante(resultados: list[Resultado], relevantes: set[str]) -> int | None:
    for posicao, r in enumerate(resultados, start=1):
        if r.chave_origem in relevantes:
            return posicao
    return None


def avaliar(conn: psycopg.Connection, perguntas: list[Pergunta], codificar: Callable[[str], list[float]] | None = None,
            configuracoes: list[Configuracao] | None = None, filtrar_companhia: bool = True,
            ao_avancar: Callable[[int, int], None] | None = None) -> list[Resposta]:
    """Roda as perguntas e devolve uma resposta por pergunta e configuração.

    Sem `codificar`, só as configurações por palavras são avaliadas.
    """
    configuracoes = configuracoes or configuracoes_padrao()
    if codificar is None:
        configuracoes = [c for c in configuracoes if c.modo == "textual"]
    maximo = max(c.candidatos for c in configuracoes)
    companhias = dict(conn.execute("SELECT cd_cvm, id FROM companhia WHERE cd_cvm IS NOT NULL").fetchall())
    respostas: list[Resposta] = []
    for numero, p in enumerate(perguntas, start=1):
        if filtrar_companhia and p.cd_cvm not in companhias:
            raise ValueError(f"{p.id}: companhia com código CVM {p.cd_cvm} não está no banco.")
        filtros = Filtros(companhias=[companhias[p.cd_cvm]]) if filtrar_companhia else Filtros()

        inicio = time.monotonic()
        textual = buscar_textual(conn, p.pergunta, filtros, maximo)
        tempo_textual = time.monotonic() - inicio
        vetorial, tempo_vetorial = [], 0.0
        if codificar is not None:
            inicio = time.monotonic()
            vetorial = buscar_vetorial(conn, codificar(p.pergunta), filtros, maximo)
            tempo_vetorial = time.monotonic() - inicio
        por_titulo = []
        if any(c.peso_titulo for c in configuracoes):
            inicio = time.monotonic()
            por_titulo = buscar_por_titulo(conn, p.pergunta, codificar(p.pergunta) if codificar else None, filtros, maximo)
            tempo_titulo = time.monotonic() - inicio
        anos = anos_da_consulta(p.pergunta)

        for c in configuracoes:
            por_palavras = textual[: c.candidatos] if c.modo in ("textual", "hibrida") else []
            por_significado = vetorial[: c.candidatos] if c.modo in ("vetorial", "hibrida") else []
            # Cópias: a fusão anota posições e pontuação nos próprios resultados.
            titulos = por_titulo[: c.candidatos] if c.modo == "hibrida" and c.peso_titulo else []
            fundidos = fundir(copy.deepcopy(por_palavras), copy.deepcopy(por_significado), c.constante,
                              (1.0, c.peso_vetorial), copy.deepcopy(titulos), c.peso_titulo)
            primeiros = reduzir_repeticoes(fundidos, PROFUNDIDADE, anos=anos)
            segundos = ((tempo_textual if por_palavras else 0.0) + (tempo_vetorial if por_significado else 0.0)
                        + (tempo_titulo if titulos else 0.0))
            respostas.append(Resposta(p, c.nome, posicao_do_primeiro_relevante(primeiros, p.relevantes),
                                      segundos, primeiros,
                                      posicao_do_primeiro_relevante(primeiros, p.originais or p.relevantes)))
        if ao_avancar:
            ao_avancar(numero, len(perguntas))
    return respostas


def resumir(respostas: list[Resposta]) -> dict[str, dict]:
    """Medidas por configuração: Recall@k, MRR@10, tempo médio e Recall@5 por tipo de pergunta."""
    por_modo: dict[str, list[Resposta]] = defaultdict(list)
    for r in respostas:
        por_modo[r.modo].append(r)
    resumo = {}
    for modo in por_modo:
        lista = por_modo[modo]
        n = len(lista)
        tipos: dict[str, list[Resposta]] = defaultdict(list)
        for r in lista:
            tipos[r.pergunta.tipo].append(r)
        resumo[modo] = {
            "perguntas": n,
            **{f"recall@{k}": sum(r.acertou(k) for r in lista) / n for k in CORTES},
            "mrr@10": sum(1 / r.posicao for r in lista if r.posicao) / n,
            "recall@5_original": sum(
                r.posicao_original is not None and r.posicao_original <= 5 for r in lista) / n,
            "segundos": sum(r.segundos for r in lista) / n,
            "por_tipo": {t: (sum(r.acertou(5) for r in rs) / len(rs), len(rs)) for t, rs in sorted(tipos.items())},
        }
    return resumo


def _pct(valor: float) -> str:
    return f"{valor * 100:.0f}%".replace(".", ",")


def gerar_revisao(respostas: list[Resposta], configuracao: str, saida: Path, caracteres: int = 1500) -> int:
    """Grava o texto dos 5 primeiros resultados das perguntas erradas, para julgar se respondem à pergunta."""
    erros = [r for r in respostas if r.modo == configuracao and not r.acertou(5)]
    linhas = [
        "# Resultados das perguntas erradas, para revisão do gabarito",
        "",
        f"Configuração: {configuracao}. {len(erros)} perguntas sem documento do gabarito entre os 5 primeiros.",
        "Para cada uma, os 5 primeiros trechos, com a chave do documento, para julgar se algum também responde.",
        "",
    ]
    for r in erros:
        linhas += [f"## {r.pergunta.id} — {r.pergunta.companhia}", "",
                   f"**Pergunta:** {r.pergunta.pergunta}", "", f"**Gabarito atual:** {r.pergunta.criterio}", ""]
        for numero, x in enumerate(r.primeiros[:5], start=1):
            texto = " ".join(x.texto.split())[:caracteres]
            linhas += [f"### {numero}. {x.dt_referencia or 'sem data'} — {x.titulo}", "",
                       f"Chave: `{x.chave_origem}`", "", f"> {texto}", ""]
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return len(erros)


def gerar_relatorio(respostas: list[Resposta], meta: float, parametros: dict, saida: Path,
                    detalhes: Path | None = None) -> dict[str, dict]:
    resumo = resumir(respostas)
    modos = list(resumo)
    n = resumo[modos[0]]["perguntas"]
    melhor = max(modos, key=lambda m: (resumo[m]["recall@5"], resumo[m]["mrr@10"], -resumo[m]["segundos"]))
    linhas = [
        "# Avaliação da recuperação no piloto documental",
        "",
        f"Gerado em {dt.datetime.now():%d/%m/%Y %H:%M}. {n} perguntas de referência; a busca acerta quando ao menos",
        "um documento que responde à pergunta aparece entre os primeiros trechos devolvidos.",
        "",
        "Parâmetros: " + "; ".join(f"{k} = {v}" for k, v in parametros.items()) + ".",
        "",
        "## Resultado por configuração",
        "",
        "| Configuração | " + " | ".join(f"Recall@{k}" for k in CORTES) + " | MRR@10 | Tempo por pergunta |",
        "|---|" + "---|" * (len(CORTES) + 2),
    ]
    for m in modos:
        destaque = "**" if m == melhor else ""
        linhas.append(
            f"| {destaque}{m}{destaque} | " + " | ".join(_pct(resumo[m][f"recall@{k}"]) for k in CORTES)
            + f" | {resumo[m]['mrr@10']:.2f}".replace(".", ",") + f" | {resumo[m]['segundos']:.2f} s |".replace(".", ",")
        )
    acrescidas = sum(1 for p in {r.pergunta.id: r.pergunta for r in respostas}.values() if p.acrescimos)
    if acrescidas:
        linhas += [
            "",
            f"O gabarito tem acréscimos revisados em {acrescidas} perguntas: documentos de outro tipo que também",
            "respondem à pergunta, identificados lendo os resultados da busca. Só com o gabarito original, o Recall@5 seria:",
            "",
            "| Configuração | Recall@5 com o gabarito completo | Recall@5 só com o gabarito original |",
            "|---|---|---|",
        ] + [f"| {m} | {_pct(resumo[m]['recall@5'])} | {_pct(resumo[m]['recall@5_original'])} |" for m in modos]
    situacao = "atinge" if resumo[melhor]["recall@5"] >= meta else "não atinge"
    linhas += [
        "",
        f"Meta: Recall@5 de {_pct(meta)}. A melhor configuração ({melhor}, {_pct(resumo[melhor]['recall@5'])}) {situacao} a meta.",
    ]
    if len(modos) > 3:
        linhas += [
            "",
            f"Com {n} perguntas, cada pergunta vale {100 / n:.1f} pontos percentuais. Diferenças de um ou dois acertos",
            "entre configurações podem ser acaso; a escolha deve preferir a regulagem mais simples entre as empatadas.",
        ]

    linhas += ["", "## Recall@5 por tipo de pergunta", "",
               "| Configuração | " + " | ".join(
                   f"{t} ({q})" for t, (_, q) in resumo[modos[0]]["por_tipo"].items()) + " |",
               "|---|" + "---|" * len(resumo[modos[0]]["por_tipo"])]
    for m in modos:
        linhas.append(f"| {m} | " + " | ".join(_pct(v) for v, _ in resumo[m]["por_tipo"].values()) + " |")

    # Erros da melhor configuração, com o que veio no lugar.
    erros = [r for r in respostas if r.modo == melhor and not r.acertou(5)]
    principais = [m for m in modos if m in (melhor, "Por palavras", "Por significado")] if len(modos) > 4 else modos
    linhas += ["", f"## Perguntas em que a melhor configuração errou ({len(erros)})", ""]
    por_pergunta = {(r.pergunta.id, r.modo): r for r in respostas}
    for r in erros:
        posicoes = ", ".join(f"{m}: {por_pergunta[(r.pergunta.id, m)].posicao or 'fora dos 10'}" for m in principais)
        linhas += [
            f"**{r.pergunta.id} — {r.pergunta.companhia}** ({r.pergunta.tipo}): {r.pergunta.pergunta}",
            f"- Considera correto: {r.pergunta.criterio}",
            f"- Posição do primeiro documento correto: {posicoes}",
            "- Primeiros resultados: " + "; ".join(
                f"{x.dt_referencia or 'sem data'} {x.titulo[:60]}" for x in r.primeiros[:3]
            ),
            "",
        ]
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text("\n".join(linhas) + "\n", encoding="utf-8")

    if detalhes:
        with open(detalhes, "w", encoding="utf-8", newline="") as arquivo:
            escritor = csv.writer(arquivo, delimiter=";")
            escritor.writerow(["id", "companhia", "tipo", "configuracao", "posicao", "segundos", "pergunta", "primeiros"])
            for r in respostas:
                escritor.writerow([
                    r.pergunta.id, r.pergunta.companhia, r.pergunta.tipo, r.modo, r.posicao or "",
                    f"{r.segundos:.3f}", r.pergunta.pergunta,
                    " | ".join(f"{x.chave_origem} {x.titulo[:50]}" for x in r.primeiros[:5]),
                ])
    return resumo
