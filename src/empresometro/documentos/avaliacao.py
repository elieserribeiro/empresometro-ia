"""Avaliação da recuperação: mede se a busca encontra os documentos certos.

Cada pergunta do conjunto de referência traz as chaves dos documentos que a respondem.
A busca acerta quando ao menos um deles aparece entre os k primeiros trechos devolvidos.

Para cada pergunta, as listas por palavras e por significado são calculadas uma vez e
combinadas de três formas (só palavras, só significado e híbrida). Assim as três
comparações usam exatamente os mesmos candidatos.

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
    CANDIDATOS, CONSTANTE_RRF, Filtros, Resultado, buscar_textual, buscar_vetorial, fundir, reduzir_repeticoes,
)

MODOS = ("textual", "vetorial", "hibrida")
NOMES_DOS_MODOS = {"textual": "Por palavras", "vetorial": "Por significado", "hibrida": "Híbrida"}
CORTES = (1, 3, 5, 10)
PROFUNDIDADE = 10


@dataclass
class Pergunta:
    id: str
    companhia: str
    cd_cvm: int
    tipo: str
    pergunta: str
    criterio: str
    relevantes: set[str]


@dataclass
class Resposta:
    pergunta: Pergunta
    modo: str
    posicao: int | None                      # posição do primeiro documento relevante (1 = primeiro)
    segundos: float
    primeiros: list[Resultado] = field(default_factory=list)

    def acertou(self, k: int) -> bool:
        return self.posicao is not None and self.posicao <= k


def carregar_conjunto(caminho: str | Path) -> list[Pergunta]:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    perguntas = [
        Pergunta(p["id"], p["companhia"], int(p["cd_cvm"]), p["tipo"], p["pergunta"], p["criterio"], set(p["relevantes"]))
        for p in dados["perguntas"]
    ]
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
            candidatos: int = CANDIDATOS, constante: int = CONSTANTE_RRF, filtrar_companhia: bool = True,
            ao_avancar: Callable[[int, int], None] | None = None) -> list[Resposta]:
    """Roda as perguntas e devolve uma resposta por pergunta e modo de busca.

    Sem `codificar`, só a busca por palavras é avaliada.
    """
    companhias = dict(conn.execute("SELECT cd_cvm, id FROM companhia WHERE cd_cvm IS NOT NULL").fetchall())
    respostas: list[Resposta] = []
    for numero, p in enumerate(perguntas, start=1):
        if filtrar_companhia and p.cd_cvm not in companhias:
            raise ValueError(f"{p.id}: companhia com código CVM {p.cd_cvm} não está no banco.")
        filtros = Filtros(companhias=[companhias[p.cd_cvm]]) if filtrar_companhia else Filtros()

        inicio = time.monotonic()
        textual = buscar_textual(conn, p.pergunta, filtros, candidatos)
        tempo_textual = time.monotonic() - inicio
        listas = {"textual": (textual, [])}
        tempos = {"textual": tempo_textual}
        if codificar is not None:
            inicio = time.monotonic()
            vetorial = buscar_vetorial(conn, codificar(p.pergunta), filtros, candidatos)
            tempo_vetorial = time.monotonic() - inicio
            listas["vetorial"] = ([], vetorial)
            listas["hibrida"] = (textual, vetorial)
            tempos["vetorial"] = tempo_vetorial
            tempos["hibrida"] = tempo_textual + tempo_vetorial

        for modo, (por_palavras, por_significado) in listas.items():
            # Cópias: a fusão anota posições e pontuação nos próprios resultados.
            fundidos = fundir(copy.deepcopy(por_palavras), copy.deepcopy(por_significado), constante)
            primeiros = reduzir_repeticoes(fundidos, PROFUNDIDADE)
            respostas.append(Resposta(p, modo, posicao_do_primeiro_relevante(primeiros, p.relevantes),
                                      tempos[modo], primeiros))
        if ao_avancar:
            ao_avancar(numero, len(perguntas))
    return respostas


def resumir(respostas: list[Resposta]) -> dict[str, dict]:
    """Medidas por modo: Recall@k, MRR@10, tempo médio e Recall@5 por tipo de pergunta."""
    por_modo: dict[str, list[Resposta]] = defaultdict(list)
    for r in respostas:
        por_modo[r.modo].append(r)
    resumo = {}
    for modo in [m for m in MODOS if m in por_modo]:
        lista = por_modo[modo]
        n = len(lista)
        tipos: dict[str, list[Resposta]] = defaultdict(list)
        for r in lista:
            tipos[r.pergunta.tipo].append(r)
        resumo[modo] = {
            "perguntas": n,
            **{f"recall@{k}": sum(r.acertou(k) for r in lista) / n for k in CORTES},
            "mrr@10": sum(1 / r.posicao for r in lista if r.posicao) / n,
            "segundos": sum(r.segundos for r in lista) / n,
            "por_tipo": {t: (sum(r.acertou(5) for r in rs) / len(rs), len(rs)) for t, rs in sorted(tipos.items())},
        }
    return resumo


def _pct(valor: float) -> str:
    return f"{valor * 100:.0f}%".replace(".", ",")


def gerar_relatorio(respostas: list[Resposta], meta: float, parametros: dict, saida: Path,
                    detalhes: Path | None = None) -> dict[str, dict]:
    resumo = resumir(respostas)
    modos = list(resumo)
    n = resumo[modos[0]]["perguntas"]
    linhas = [
        "# Avaliação da recuperação no piloto documental",
        "",
        f"Gerado em {dt.datetime.now():%d/%m/%Y %H:%M}. {n} perguntas de referência; a busca acerta quando ao menos",
        "um documento que responde à pergunta aparece entre os primeiros trechos devolvidos.",
        "",
        "Parâmetros: " + "; ".join(f"{k} = {v}" for k, v in parametros.items()) + ".",
        "",
        "## Resultado por modo de busca",
        "",
        "| Medida | " + " | ".join(NOMES_DOS_MODOS[m] for m in modos) + " |",
        "|---|" + "---|" * len(modos),
    ]
    for k in CORTES:
        linhas.append(f"| Recall@{k} | " + " | ".join(_pct(resumo[m][f"recall@{k}"]) for m in modos) + " |")
    linhas.append("| MRR@10 | " + " | ".join(f"{resumo[m]['mrr@10']:.2f}".replace(".", ",") for m in modos) + " |")
    linhas.append("| Tempo médio por pergunta | " + " | ".join(
        f"{resumo[m]['segundos']:.2f} s".replace(".", ",") for m in modos) + " |")

    melhor = max(modos, key=lambda m: (resumo[m]["recall@5"], resumo[m]["mrr@10"]))
    situacao = "atinge" if resumo[melhor]["recall@5"] >= meta else "não atinge"
    linhas += [
        "",
        f"Meta: Recall@5 de {_pct(meta)}. O melhor modo ({NOMES_DOS_MODOS[melhor]}, {_pct(resumo[melhor]['recall@5'])}) {situacao} a meta.",
        "",
        "## Recall@5 por tipo de pergunta",
        "",
        "| Tipo | Perguntas | " + " | ".join(NOMES_DOS_MODOS[m] for m in modos) + " |",
        "|---|---|" + "---|" * len(modos),
    ]
    for tipo, (_, quantidade) in resumo[modos[0]]["por_tipo"].items():
        linhas.append(f"| {tipo} | {quantidade} | " + " | ".join(_pct(resumo[m]["por_tipo"][tipo][0]) for m in modos) + " |")

    # Erros do melhor modo, com o que veio no lugar.
    erros = [r for r in respostas if r.modo == melhor and not r.acertou(5)]
    linhas += ["", f"## Perguntas em que a busca {NOMES_DOS_MODOS[melhor].lower()} errou ({len(erros)})", ""]
    por_pergunta = {(r.pergunta.id, r.modo): r for r in respostas}
    for r in erros:
        posicoes = ", ".join(
            f"{NOMES_DOS_MODOS[m].lower()}: {por_pergunta[(r.pergunta.id, m)].posicao or 'fora dos 10'}" for m in modos
        )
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
            escritor.writerow(["id", "companhia", "tipo", "modo", "posicao", "segundos", "pergunta", "primeiros"])
            for r in respostas:
                escritor.writerow([
                    r.pergunta.id, r.pergunta.companhia, r.pergunta.tipo, r.modo, r.posicao or "",
                    f"{r.segundos:.3f}", r.pergunta.pergunta,
                    " | ".join(f"{x.chave_origem} {x.titulo[:50]}" for x in r.primeiros[:5]),
                ])
    return resumo
