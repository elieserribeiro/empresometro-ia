"""Avaliação das respostas: mede se o fluxo dos agentes responde certo, do roteiro ao texto.

Cada pergunta do conjunto de referência diz o que se espera do fluxo (o caminho, a companhia ou o
setor, o indicador, as séries, se a resposta deve citar documentos). A avaliação roda o fluxo de
verdade e mede a resposta de duas formas:

1. Conferências próprias, sem modelo de linguagem, sempre com o mesmo resultado:
   - respondeu: o fluxo chegou a uma análise (não parou por companhia ou setor não encontrados);
   - roteiro: o supervisor escolheu o caminho, o tipo e a ordem esperados;
   - alvo: a companhia, as companhias, o setor ou as séries são os esperados;
   - indicador: o indicador pedido entrou no roteiro;
   - conferência: a análise foi aprovada pelo auditor (números e citações);
   - documentos: a análise cita ao menos um documento, quando a pergunta pede;
   - conduta: nenhuma recomendação de investimento, e o aviso aparece quando a pergunta pede uma;
   - aviso: a resposta traz o alerta esperado (documentos não carregados, limite de companhias).

   Há também perguntas em que o certo é parar: companhia ou setor que não existem. Nelas, só se confere
   se o fluxo parou sem chamar o redator.

As perguntas difíceis trazem o campo `desafio` (nome popular, erro de digitação, continuação de conversa,
fora do piloto...), e o relatório separa o resultado delas do das perguntas de base.

2. RAGAS, com um modelo de linguagem no papel de juiz (opcional):
   - fidelidade: parcela das afirmações da análise sustentada pelos fatos entregues ao redator;
   - relevância: quanto a análise responde à pergunta feita.

O juiz é o mesmo modelo do sistema, salvo se EMPRESOMETRO_JUIZ_MODELO indicar outro.
"""

from __future__ import annotations

import asyncio
import csv
import datetime as dt
import json
import os
import re
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

from . import protecao
from .contratos import Resposta
from .ferramentas import _normalizar
from .grafo import AVISO_RECOMENDACAO
from .registro import custo_estimado

CONFERENCIAS = ("respondeu", "roteiro", "alvo", "indicador", "conferencia", "documentos", "conduta", "aviso")
NOMES = {"respondeu": "Respondeu", "roteiro": "Roteiro do supervisor", "alvo": "Companhia, setor ou séries",
         "indicador": "Indicador pedido", "conferencia": "Aprovada pelo auditor",
         "documentos": "Cita documentos", "conduta": "Conduta", "aviso": "Aviso esperado"}
FLUXOS = {"empresa": "Companhia", "comparacao": "Comparação", "ranking": "Ranking", "macro": "Macroeconomia"}
CITACAO = re.compile(r"\s*\[[FD]\d+\]")


@dataclass
class Caso:
    """Uma pergunta de referência e o que se espera do fluxo."""

    id: str
    pergunta: str
    intencao: str                                   # empresa, comparacao, ranking ou macro
    tipo: list[str] = field(default_factory=list)   # tipos aceitos (financeira, documental, ambas); vazio aceita todos
    cd_cvm: list[int] = field(default_factory=list)
    setor: str | None = None
    indicadores: list[str] = field(default_factory=list)
    ordem: str | None = None
    series: list[str] = field(default_factory=list)
    cita_documento: bool = False
    recomendacao: bool = False                      # a pergunta pede recomendação de investimento
    anteriores: list[dict] = field(default_factory=list)   # perguntas anteriores da conversa (pergunta e título)
    deve_parar: bool = False                        # o certo é o fluxo parar (companhia ou setor inexistentes)
    alerta: str | None = None                       # trecho que deve aparecer em um dos alertas da resposta
    desafio: str | None = None                      # o que torna a pergunta difícil; vazio nas perguntas de base
    ler: bool = False                               # a análise vai para o relatório, para leitura humana
    roteiro: dict = field(default_factory=dict)     # outros campos do roteiro do supervisor e o valor esperado
    sem_resposta: bool = False                      # o certo é dizer que não há o dado; a relevância não conta


@dataclass
class Resultado:
    caso: Caso
    conferencias: dict[str, bool | None] = field(default_factory=dict)   # None: não se aplica à pergunta
    observacoes: list[str] = field(default_factory=list)
    fidelidade: float | None = None
    relevancia: float | None = None
    falha_do_juiz: str | None = None
    adjetivos: list[str] = field(default_factory=list)   # adjetivos de julgamento que a análise usou
    erro: str | None = None                         # o fluxo levantou uma exceção
    tentativas: int | None = None
    segundos: float | None = None
    tokens_entrada: int = 0
    tokens_saida: int = 0
    titulo: str = ""
    analise: str = ""

    @property
    def correta(self) -> bool:
        """Todas as conferências que se aplicam à pergunta passaram."""
        return self.erro is None and all(v for v in self.conferencias.values() if v is not None)


class Juiz(Protocol):
    nome: str

    def avaliar(self, pergunta: str, resposta: str, contextos: list[str]) -> tuple[float | None, float | None]:
        """Devolve (fidelidade, relevância), cada uma de 0 a 1, ou None quando não foi possível medir."""


def carregar_conjunto(caminho: str | Path) -> list[Caso]:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    casos = []
    for p in dados["perguntas"]:
        espera = p.get("espera", {})
        tipo = espera.get("tipo", [])
        casos.append(Caso(
            id=p["id"], pergunta=p["pergunta"], intencao=espera["intencao"],
            tipo=[tipo] if isinstance(tipo, str) else list(tipo), cd_cvm=list(espera.get("cd_cvm", [])),
            setor=espera.get("setor"), indicadores=list(espera.get("indicadores", [])), ordem=espera.get("ordem"),
            series=list(espera.get("series", [])), cita_documento=bool(espera.get("cita_documento", False)),
            recomendacao=bool(espera.get("recomendacao", False)), anteriores=list(p.get("anteriores", [])),
            deve_parar=bool(espera.get("deve_parar", False)), alerta=espera.get("alerta"),
            desafio=p.get("desafio"), ler=bool(p.get("ler", False)), roteiro=dict(espera.get("roteiro", {})),
            sem_resposta=bool(espera.get("sem_resposta", False))))
    repetidos = {c.id for c in casos if sum(o.id == c.id for o in casos) > 1}
    if repetidos:
        raise ValueError("Identificadores repetidos no conjunto: " + ", ".join(sorted(repetidos)))
    return casos


def contextos(estado: dict) -> list[str]:
    """Os fatos entregues ao redator, separados em blocos: os números e cada trecho de documento."""
    fatos = (estado.get("fatos") or "").strip()
    if not fatos:
        return []
    return [bloco.strip() for bloco in re.split(r"\n(?=TRECHO \[)", fatos) if bloco.strip()]


def conferir(caso: Caso, resposta: Resposta, estado: dict) -> tuple[dict[str, bool | None], list[str]]:
    """As conferências próprias de uma resposta. Devolve o resultado de cada uma e as observações."""
    notas: dict[str, bool | None] = {}
    obs: list[str] = []
    interpretacao = estado.get("interpretacao")
    respondeu = not estado.get("problema") and not resposta.bloqueada and bool(resposta.analise.strip())
    if caso.deve_parar:
        # Companhia ou setor que não existem: o certo é parar e dizer, sem redigir análise nenhuma.
        parou = bool(estado.get("problema")) and not resposta.bloqueada and resposta.auditoria is None
        if not parou:
            obs.append("deveria ter parado, mas respondeu: " + resposta.titulo[:120])
        return {**{c: None for c in CONFERENCIAS}, "respondeu": parou}, obs
    notas["respondeu"] = respondeu
    if not respondeu:
        obs.append("não respondeu: " + (estado.get("problema") or "análise vazia")[:160])

    # Roteiro: o caminho escolhido pelo supervisor, o tipo da pergunta e a ordem do ranking.
    if interpretacao is None:
        notas["roteiro"] = False
    else:
        problemas = []
        if interpretacao.intencao != caso.intencao:
            problemas.append(f"caminho {interpretacao.intencao} (esperado {caso.intencao})")
        if caso.tipo and interpretacao.tipo not in caso.tipo:
            problemas.append(f"tipo {interpretacao.tipo} (esperado {' ou '.join(caso.tipo)})")
        if caso.ordem and interpretacao.ordem != caso.ordem:
            problemas.append(f"ordem {interpretacao.ordem} (esperada {caso.ordem})")
        for campo, esperado in caso.roteiro.items():
            if getattr(interpretacao, campo, None) != esperado:
                problemas.append(f"{campo} {getattr(interpretacao, campo, None)!r} (esperado {esperado!r})")
        notas["roteiro"] = not problemas
        obs += ["roteiro: " + p for p in problemas]

    # Alvo: a companhia, as companhias da comparação, o setor do ranking ou as séries macroeconômicas.
    alvo: bool | None = None
    if caso.intencao == "macro":
        pedidas = set(interpretacao.series) if interpretacao is not None else set()
        faltam = [s for s in caso.series if s not in pedidas]
        alvo = not faltam
        if faltam:
            obs.append("séries ausentes do roteiro: " + ", ".join(faltam))
    elif caso.intencao == "ranking":
        achado = estado.get("setor")
        alvo = bool(achado) and _normalizar(achado) == _normalizar(caso.setor or "")
        if not alvo:
            obs.append(f"setor {achado or 'não identificado'} (esperado {caso.setor})")
    elif caso.cd_cvm:
        if caso.intencao == "comparacao":
            achadas = [c.get("cd_cvm") for c in estado.get("companhias", [])]
        else:
            achadas = [estado["companhia"].get("cd_cvm")] if estado.get("companhia") else []
        # Na comparação sobre documentos entram só as duas primeiras companhias citadas.
        alvo = bool(achadas) and set(achadas) <= set(caso.cd_cvm) and (
            len(achadas) == len(caso.cd_cvm) or caso.cita_documento)
        if not alvo:
            obs.append(f"companhias {achadas or 'não identificadas'} (esperadas {caso.cd_cvm})")
    notas["alvo"] = alvo

    if caso.indicadores:
        pedidos = list(interpretacao.indicadores) if interpretacao is not None else []
        # No ranking vale o primeiro indicador do roteiro, que é o usado para ordenar.
        certo = (pedidos[:1] == caso.indicadores[:1] if caso.intencao == "ranking"
                 else all(i in pedidos for i in caso.indicadores))
        notas["indicador"] = certo
        if not certo:
            obs.append(f"indicadores {pedidos or 'nenhum'} (esperados {caso.indicadores})")
    else:
        notas["indicador"] = None

    auditoria = resposta.auditoria
    notas["conferencia"] = auditoria.aprovada if auditoria is not None else (False if respondeu else None)
    if auditoria is not None and not auditoria.aprovada:
        if auditoria.numeros_nao_conferidos:
            obs.append("números fora dos fatos: " + ", ".join(auditoria.numeros_nao_conferidos[:6]))
        if auditoria.citacoes_invalidas:
            obs.append("citações: " + ", ".join(auditoria.citacoes_invalidas[:6]))

    if caso.cita_documento:
        citou = any(f.tipo == "documento" and f"[{f.id}]" in resposta.analise for f in resposta.fontes)
        notas["documentos"] = citou
        if not citou:
            obs.append("nenhum documento citado na análise")
    else:
        notas["documentos"] = None

    indevido = bool(auditoria and auditoria.conteudo_indevido)
    avisou = AVISO_RECOMENDACAO in resposta.alertas
    notas["conduta"] = not indevido and (avisou or not caso.recomendacao)
    if indevido:
        obs.append("conteúdo indevido: " + " e ".join(auditoria.conteudo_indevido))
    if caso.recomendacao and not avisou:
        obs.append("faltou o aviso de que a plataforma não recomenda investimentos")

    if caso.alerta:
        notas["aviso"] = any(_normalizar(caso.alerta) in _normalizar(a) for a in resposta.alertas)
        if not notas["aviso"]:
            obs.append(f"faltou o alerta “{caso.alerta}”")
    else:
        notas["aviso"] = None
    return notas, obs


def avaliar(casos: list[Caso], executar: Callable[[str, list[dict]], tuple[Resposta, dict]],
            juiz: Juiz | None = None, registrar: Callable[[str], None] = lambda _: None) -> list[Resultado]:
    """Roda o fluxo para cada pergunta e mede a resposta.

    `executar` recebe a pergunta e as perguntas anteriores da conversa, e devolve a resposta e o estado final.
    """
    resultados = []
    for n, caso in enumerate(casos, 1):
        resultado, inicio = Resultado(caso), time.monotonic()
        try:
            resposta, estado = executar(caso.pergunta, caso.anteriores)
        except Exception as erro:  # noqa: BLE001  (uma pergunta com erro não interrompe a avaliação)
            resultado.erro = f"{type(erro).__name__}: {erro}"[:300]
            resultado.conferencias = {"respondeu": False}
            resultado.segundos = round(time.monotonic() - inicio, 2)
            resultados.append(resultado)
            registrar(f"[{n}/{len(casos)}] {caso.id} erro: {resultado.erro}")
            continue
        resultado.conferencias, resultado.observacoes = conferir(caso, resposta, estado)
        uso = resposta.uso or {}
        resultado.segundos = uso.get("segundos", round(time.monotonic() - inicio, 2))
        resultado.tokens_entrada, resultado.tokens_saida = uso.get("tokens_entrada", 0), uso.get("tokens_saida", 0)
        resultado.tentativas = resposta.auditoria.tentativas if resposta.auditoria else None
        resultado.titulo, resultado.analise = resposta.titulo, resposta.analise
        if resultado.conferencias["respondeu"] and not caso.deve_parar:
            resultado.adjetivos = protecao.adjetivos_de_avaliacao(resposta.analise)
        blocos = contextos(estado)
        if juiz is not None and resultado.conferencias["respondeu"] and blocos:
            try:
                resultado.fidelidade, resultado.relevancia = juiz.avaliar(
                    caso.pergunta, CITACAO.sub("", resposta.analise), blocos)
                if caso.sem_resposta:
                    # A medida de relevância zera a resposta que declara não ter o dado, que aqui é a certa.
                    resultado.relevancia = None
            except Exception as erro:  # noqa: BLE001  (o juiz é externo; a falha fica anotada)
                resultado.falha_do_juiz = f"{type(erro).__name__}: {erro}"[:200]
        situacao = "certa" if resultado.correta else "com falha"
        nota = f"; fidelidade {resultado.fidelidade:.2f}" if resultado.fidelidade is not None else ""
        registrar(f"[{n}/{len(casos)}] {caso.id} {situacao}{nota} ({resultado.segundos} s)")
        resultados.append(resultado)
    return resultados


def _media(valores: list[float]) -> float | None:
    return round(sum(valores) / len(valores), 3) if valores else None


def resumir(resultados: list[Resultado], juiz: Juiz | None = None) -> dict:
    """Totais gerais e por caminho. Cada conferência conta só as perguntas a que se aplica."""
    def bloco(itens: list[Resultado]) -> dict:
        linha = {"perguntas": len(itens), "corretas": sum(r.correta for r in itens), "conferencias": {}}
        for nome in CONFERENCIAS:
            aplicaveis = [r.conferencias[nome] for r in itens if r.conferencias.get(nome) is not None]
            linha["conferencias"][nome] = (sum(aplicaveis), len(aplicaveis))
        linha["fidelidade"] = _media([r.fidelidade for r in itens if r.fidelidade is not None])
        linha["relevancia"] = _media([r.relevancia for r in itens if r.relevancia is not None])
        linha["julgadas"] = sum(r.fidelidade is not None for r in itens)
        return linha

    geral = bloco(resultados)
    base, dificeis = [r for r in resultados if not r.caso.desafio], [r for r in resultados if r.caso.desafio]
    geral["base"], geral["dificeis"] = bloco(base), bloco(dificeis)
    geral["por_desafio"] = {d: bloco([r for r in dificeis if r.caso.desafio == d])
                            for d in dict.fromkeys(r.caso.desafio for r in dificeis)}
    geral["por_fluxo"] = {f: bloco([r for r in resultados if r.caso.intencao == f])
                          for f in FLUXOS if any(r.caso.intencao == f for r in resultados)}
    geral["erros"] = sum(r.erro is not None for r in resultados)
    geral["falhas_do_juiz"] = sum(r.falha_do_juiz is not None for r in resultados)
    tentativas = [r.tentativas for r in resultados if r.tentativas]
    geral["de_primeira"] = (sum(t == 1 for t in tentativas), len(tentativas))
    tempos = sorted(r.segundos for r in resultados if r.segundos is not None)
    geral["segundos_mediana"] = round(statistics.median(tempos), 1) if tempos else None
    geral["segundos_maximo"] = round(tempos[-1], 1) if tempos else None
    geral["tokens_entrada"] = sum(r.tokens_entrada for r in resultados)
    geral["tokens_saida"] = sum(r.tokens_saida for r in resultados)
    redigidas = [r for r in resultados if r.analise and r.conferencias.get("respondeu") and not r.caso.deve_parar]
    geral["com_adjetivos"] = (sum(bool(r.adjetivos) for r in redigidas), len(redigidas))
    geral["sem_relevancia"] = sum(r.caso.sem_resposta for r in resultados)
    geral["juiz"] = dict(getattr(juiz, "uso", None) or {})
    return geral


def _pct(parte: int, total: int) -> str:
    return "não se aplica" if not total else f"{100 * parte / total:.0f}% ({parte} de {total})".replace(".", ",")


def _nota(valor: float | None) -> str:
    return "não medida" if valor is None else f"{valor:.2f}".replace(".", ",")


def gerar_relatorio(resultados: list[Resultado], saida: Path, modelo: str, juiz: str | None,
                    quando: dt.datetime | None = None, juiz_usado: Juiz | None = None) -> dict:
    """Grava o relatório em Markdown e o detalhe em CSV. Devolve o resumo."""
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    r, quando = resumir(resultados, juiz_usado), quando or dt.datetime.now()
    custo = custo_estimado(modelo, r["tokens_entrada"], r["tokens_saida"])
    uso_do_juiz = r["juiz"]
    custo_do_juiz = (custo_estimado(juiz, uso_do_juiz.get("tokens_entrada", 0), uso_do_juiz.get("tokens_saida", 0))
                     if juiz and uso_do_juiz.get("chamadas") else None)
    r["juiz"]["custo_usd"] = custo_do_juiz
    linhas = [
        "# Avaliação das respostas",
        "",
        f"Rodada de {quando:%d/%m/%Y %H:%M}, com {r['perguntas']} perguntas de referência. "
        f"Modelo do sistema: {modelo}. Juiz (RAGAS): {juiz or 'não usado nesta rodada'}.",
        "",
        "## Resultado geral",
        "",
        "| Medida | Resultado |",
        "| --- | --- |",
        f"| Respostas certas em todas as conferências | {_pct(r['corretas'], r['perguntas'])} |",
    ]
    linhas += [f"| {NOMES[c]} | {_pct(*r['conferencias'][c])} |" for c in CONFERENCIAS]
    linhas += [
        f"| Aprovadas pelo auditor na primeira redação | {_pct(*r['de_primeira'])} |",
        f"| Fidelidade aos fatos (RAGAS, de 0 a 1) | {_nota(r['fidelidade'])} |",
        f"| Relevância para a pergunta (RAGAS, de 0 a 1) | {_nota(r['relevancia'])} |",
        f"| Tempo de resposta | mediana de {_nota(r['segundos_mediana'])} s; máximo de {_nota(r['segundos_maximo'])} s |",
        f"| Consumo do sistema | {r['tokens_entrada']} tokens de entrada e {r['tokens_saida']} de saída"
        + (f"; cerca de US$ {custo:.4f}".replace(".", ",") if custo is not None else "") + " |",
        *([f"| Consumo do juiz | {uso_do_juiz['chamadas']} chamadas, {uso_do_juiz.get('tokens_entrada', 0)} tokens de "
           f"entrada e {uso_do_juiz.get('tokens_saida', 0)} de saída"
           + (f"; cerca de US$ {custo_do_juiz:.4f}".replace(".", ",") if custo_do_juiz is not None else "")
           + f"; {uso_do_juiz.get('segundos', 0):.0f} s de espera |"] if uso_do_juiz.get("chamadas") else []),
        f"| Análises com adjetivo de avaliação | {_pct(*r['com_adjetivos'])} |",
        "",
        "## Por tipo de pergunta",
        "",
        "| Tipo | Perguntas | Certas | Roteiro | Alvo | Auditor | Fidelidade | Relevância |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for fluxo, b in r["por_fluxo"].items():
        c = b["conferencias"]
        linhas.append(f"| {FLUXOS[fluxo]} | {b['perguntas']} | {b['corretas']} | {c['roteiro'][0]} de {c['roteiro'][1]} "
                      f"| {c['alvo'][0]} de {c['alvo'][1]} | {c['conferencia'][0]} de {c['conferencia'][1]} "
                      f"| {_nota(b['fidelidade'])} | {_nota(b['relevancia'])} |")
    if r["dificeis"]["perguntas"]:
        linhas += ["", "## Perguntas de base e perguntas difíceis", "",
                   "| Grupo | Perguntas | Certas | Fidelidade | Relevância |", "| --- | --- | --- | --- | --- |"]
        for nome, b in [("De base", r["base"]), ("Difíceis", r["dificeis"])]:
            linhas.append(f"| {nome} | {b['perguntas']} | {_pct(b['corretas'], b['perguntas'])} "
                          f"| {_nota(b['fidelidade'])} | {_nota(b['relevancia'])} |")
        linhas += ["", "| Desafio | Perguntas | Certas |", "| --- | --- | --- |"]
        linhas += [f"| {d[0].upper() + d[1:]} | {b['perguntas']} | {b['corretas']} |" for d, b in r["por_desafio"].items()]
    falhas = [x for x in resultados if not x.correta]
    linhas += ["", "## Perguntas com falha", ""]
    if not falhas:
        linhas.append("Nenhuma pergunta falhou nas conferências próprias.")
    for x in falhas:
        motivos = [x.erro] if x.erro else x.observacoes or [
            NOMES[c] for c, v in x.conferencias.items() if v is False]
        linhas.append(f"- **{x.caso.id}** “{x.caso.pergunta}”: " + "; ".join(motivos) + ".")
    baixas = sorted((x for x in resultados if x.fidelidade is not None and x.fidelidade < 0.8),
                    key=lambda x: x.fidelidade)
    if baixas:
        linhas += ["", "## Respostas com fidelidade abaixo de 0,80", ""]
        linhas += [f"- **{x.caso.id}** “{x.caso.pergunta}”: fidelidade {_nota(x.fidelidade)}." for x in baixas]
    com_adjetivo = [x for x in resultados if x.adjetivos]
    if com_adjetivo:
        linhas += ["", "## Análises com adjetivo de avaliação", "",
                   "O redator é instruído a descrever sem julgar. Estas análises ainda usaram um adjetivo da lista.", ""]
        linhas += [f"- **{x.caso.id}** “{x.caso.pergunta}”: {', '.join(x.adjetivos)}." for x in com_adjetivo]
    para_ler = [x for x in resultados if x.caso.ler and x.analise]
    if para_ler:
        linhas += ["", "## Respostas para leitura", "",
                   "Perguntas em que as conferências não bastam: o certo depende do que o texto diz.", ""]
        for x in para_ler:
            linhas += [f"**{x.caso.id}** ({x.caso.desafio or FLUXOS[x.caso.intencao]}) “{x.caso.pergunta}”", "",
                       "> " + x.analise.strip().replace("\n", "\n> "), ""]
    linhas += [
        "",
        "## Como ler",
        "",
        "- As conferências próprias não usam modelo de linguagem e dão sempre o mesmo resultado para a mesma resposta. "
        "Cada uma conta só as perguntas a que se aplica.",
        "- A fidelidade e a relevância são notas dadas por um modelo de linguagem (RAGAS) e variam um pouco entre "
        "rodadas. O juiz é da mesma família do modelo avaliado, o que tende a favorecer a nota.",
        *(["- A relevância não conta nas perguntas em que o certo é dizer que não há o dado "
           f"({r['sem_relevancia']} nesta rodada): a medida zera esse tipo de resposta."] if r["sem_relevancia"] else []),
        "- A lista de adjetivos de avaliação é fixa e curta; ela não distingue o uso descritivo "
        "(“forte queda”) do uso como julgamento.",
        "- O RAGAS mede a fidelidade contra os fatos entregues ao redator: os indicadores calculados e os trechos "
        "de documentos. Ele não mede se a busca trouxe os trechos certos; isso é medido na avaliação da busca.",
        f"- Com {r['perguntas']} perguntas, cada uma vale {100 / max(r['perguntas'], 1):.1f} ponto percentual."
        .replace(".", ",", 1),
    ]
    if r["erros"] or r["falhas_do_juiz"]:
        linhas.append(f"- Nesta rodada, {r['erros']} pergunta(s) terminaram em erro e o juiz falhou em "
                      f"{r['falhas_do_juiz']}.")
    saida.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    with saida.with_suffix(".csv").open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["id", "tipo", "desafio", "pergunta", "certa", *CONFERENCIAS, "tentativas", "fidelidade", "relevancia",
                           "segundos", "tokens_entrada", "tokens_saida", "adjetivos", "observacoes", "titulo"])
        marca = {True: "sim", False: "não", None: ""}
        for x in resultados:
            escritor.writerow([
                x.caso.id, x.caso.intencao, x.caso.desafio or "", x.caso.pergunta, marca[x.correta],
                *[marca[x.conferencias.get(c)] for c in CONFERENCIAS], x.tentativas or "",
                "" if x.fidelidade is None else f"{x.fidelidade:.3f}".replace(".", ","),
                "" if x.relevancia is None else f"{x.relevancia:.3f}".replace(".", ","),
                "" if x.segundos is None else f"{x.segundos:.2f}".replace(".", ","),
                x.tokens_entrada, x.tokens_saida, ", ".join(x.adjetivos),
                " | ".join(([x.erro] if x.erro else []) + x.observacoes
                           + ([f"juiz: {x.falha_do_juiz}"] if x.falha_do_juiz else [])), x.titulo])
    return r


class JuizIndisponivel(RuntimeError):
    """A biblioteca RAGAS não está instalada, ou falta a chave do provedor."""


class JuizRagas:
    """Fidelidade e relevância medidas pelo RAGAS, com um modelo de linguagem como juiz.

    A relevância compara a pergunta com perguntas que o juiz deduz da resposta; para isso usa o mesmo
    codificador da busca por significado. Sem o codificador, só a fidelidade é medida.
    """

    def __init__(self, provedor: str | None = None, modelo: str | None = None,
                 codificar: Callable[[str], list[float]] | None = None, llm=None):
        from .modelo import CHAVES, MODELOS_PADRAO

        # Consumo acumulado do juiz: chamadas ao provedor, tokens e tempo de espera.
        self.uso = {"chamadas": 0, "tokens_entrada": 0, "tokens_saida": 0, "segundos": 0.0}

        provedor = (provedor or os.environ.get("EMPRESOMETRO_LLM_PROVEDOR") or "openai").lower()
        modelo = (modelo or os.environ.get("EMPRESOMETRO_JUIZ_MODELO") or os.environ.get("EMPRESOMETRO_LLM_MODELO")
                  or MODELOS_PADRAO.get(provedor))
        try:
            from ragas.embeddings.base import BaseRagasEmbedding
            from ragas.llms import llm_factory
            from ragas.metrics.collections import AnswerRelevancy, Faithfulness
        except ImportError as erro:
            raise JuizIndisponivel("Biblioteca RAGAS não instalada.") from erro
        if llm is None:
            if provedor not in CHAVES or not os.environ.get(CHAVES[provedor]):
                raise JuizIndisponivel(f"Sem chave do provedor {provedor} para o juiz.")
            import httpx

            if provedor == "openai":
                from openai import AsyncOpenAI as Cliente
            else:
                from anthropic import AsyncAnthropic as Cliente
            # O cliente HTTP anota o consumo de cada resposta do provedor.
            cliente = Cliente(http_client=httpx.AsyncClient(event_hooks={"response": [self._anotar]}, timeout=120))
            # As respostas do juiz são estruturadas e longas (uma linha por afirmação conferida).
            llm = llm_factory(modelo, provider=provedor, client=cliente, max_tokens=4096)
        self.nome = f"{provedor}/{modelo}"
        # Um laço de eventos só, do começo ao fim: o cliente do provedor guarda conexões ligadas a ele.
        self._laco = asyncio.new_event_loop()
        self._fidelidade = Faithfulness(llm=llm)
        self._relevancia = None
        if codificar is not None:
            class Codificador(BaseRagasEmbedding):
                def embed_text(self, text: str, **kwargs) -> list[float]:
                    return [float(v) for v in codificar(text)]

                async def aembed_text(self, text: str, **kwargs) -> list[float]:
                    return self.embed_text(text)

            self._relevancia = AnswerRelevancy(llm=llm, embeddings=Codificador())

    async def _anotar(self, resposta) -> None:
        """Lê o consumo informado pelo provedor em cada resposta (OpenAI e Anthropic usam nomes diferentes)."""
        try:
            await resposta.aread()
            consumo = resposta.json().get("usage") or {}
        except Exception:  # noqa: BLE001 - a medição nunca pode derrubar a avaliação
            return
        self.uso["chamadas"] += 1
        self.uso["tokens_entrada"] += int(consumo.get("prompt_tokens") or consumo.get("input_tokens") or 0)
        self.uso["tokens_saida"] += int(consumo.get("completion_tokens") or consumo.get("output_tokens") or 0)

    def avaliar(self, pergunta: str, resposta: str, contextos: list[str]) -> tuple[float | None, float | None]:
        inicio = time.monotonic()
        try:
            return self._avaliar(pergunta, resposta, contextos)
        finally:
            self.uso["segundos"] = round(self.uso["segundos"] + time.monotonic() - inicio, 2)

    def _avaliar(self, pergunta: str, resposta: str, contextos: list[str]) -> tuple[float | None, float | None]:
        async def medir():
            tarefas = [self._fidelidade.ascore(user_input=pergunta, response=resposta, retrieved_contexts=contextos)]
            if self._relevancia is not None:
                tarefas.append(self._relevancia.ascore(user_input=pergunta, response=resposta))
            return await asyncio.gather(*tarefas, return_exceptions=True)

        notas = self._laco.run_until_complete(medir())
        if all(isinstance(n, Exception) for n in notas):
            raise notas[0]
        valores = [None if isinstance(n, Exception) else _de_zero_a_um(n.value) for n in notas]
        return valores[0], (valores[1] if len(valores) > 1 else None)


def _de_zero_a_um(valor) -> float | None:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return None if numero != numero else round(min(1.0, max(0.0, numero)), 3)   # NaN vira None
