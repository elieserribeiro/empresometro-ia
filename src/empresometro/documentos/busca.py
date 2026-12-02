"""Busca nos trechos dos documentos: por palavras, por significado e a combinação das duas.

- Busca textual: usa o índice de texto do PostgreSQL (coluna `trecho.busca`).
- Busca vetorial: usa os vetores do BGE-M3 (tabela `trecho_embedding`) e o pgvector.
- Busca híbrida: junta as duas listas pela posição de cada trecho (Reciprocal Rank Fusion).

Depois da fusão, trechos quase iguais são reduzidos a um só. Isso é necessário porque o
Formulário de Referência repete textos de um ano para o outro.
"""

from __future__ import annotations

from contextlib import nullcontext
import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field

import psycopg

CONSTANTE_RRF = 60          # valor usual da fusão por posição
CANDIDATOS = 20             # quantos trechos cada busca traz antes da fusão
PESOS = (1.0, 2.0)          # importância da lista por palavras e da lista por significado na fusão
PESO_TITULO = 1.0           # importância da lista de trechos cujo documento tem o assunto no título
# Regulagem escolhida na avaliação de 29/11/2026 (docs/avaliacao): entre oito combinações,
# 20 candidatos e peso dobrado no significado ficaram entre as melhores, e a constante quase
# não fez diferença, por isso ficou o valor usual.
MAXIMO_POR_DOCUMENTO = 2    # limite de trechos do mesmo documento no resultado

# Palavras que aparecem em quase todos os documentos e não ajudam a busca textual.
TERMOS_GENERICOS = frozenset({
    "companhia", "companhias", "empresa", "empresas", "sociedade", "emissor", "emissora",
    "principal", "principais", "sobre", "qual", "quais", "informacoes", "informacao",
})


@dataclass
class Filtros:
    """Restrições opcionais da busca."""

    companhias: list[int] | None = None   # identificadores internos (companhia.id)
    fontes: list[str] | None = None       # 'IPE', 'FRE', 'PARECER'
    categorias: list[str] | None = None   # por exemplo, 'Fato Relevante'
    data_inicial: dt.date | None = None
    data_final: dt.date | None = None

    def sql(self) -> tuple[str, list]:
        condicoes, valores = ["d.situacao = 'OK'"], []
        if self.companhias:
            condicoes.append("d.companhia_id = ANY(%s)")
            valores.append(list(self.companhias))
        if self.fontes:
            condicoes.append("d.fonte = ANY(%s)")
            valores.append([f.upper() for f in self.fontes])
        if self.categorias:
            condicoes.append("d.categoria = ANY(%s)")
            valores.append(list(self.categorias))
        if self.data_inicial:
            condicoes.append("d.dt_referencia >= %s")
            valores.append(self.data_inicial)
        if self.data_final:
            condicoes.append("d.dt_referencia <= %s")
            valores.append(self.data_final)
        return " AND ".join(condicoes), valores

    @property
    def seletivo(self) -> bool:
        """Filtros que reduzem muito o universo: a busca vetorial exata fica barata e mais fiel."""
        return bool(self.companhias)


@dataclass
class Resultado:
    trecho_id: int
    texto: str
    companhia_id: int
    companhia: str
    fonte: str
    categoria: str | None
    titulo: str
    dt_referencia: dt.date | None
    pagina: int | None
    link: str | None
    documento_id: int
    chave_origem: str
    pontuacao: float = 0.0
    posicao_textual: int | None = None
    posicao_vetorial: int | None = None
    posicao_titulo: int | None = None
    semelhantes_omitidos: int = 0
    origem: list[str] = field(default_factory=list)


_COLUNAS = (
    "t.id, t.texto, d.companhia_id, c.denominacao, d.fonte, d.categoria, d.titulo, "
    "d.dt_referencia, t.pagina_inicial, d.link, d.id, d.chave_origem"
)
_JUNCOES = (
    "FROM trecho t JOIN documento_texto d ON d.id = t.documento_texto_id "
    "JOIN companhia c ON c.id = d.companhia_id"
)


def _montar(linha) -> Resultado:
    return Resultado(*linha)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def termos_da_consulta(consulta: str) -> list[str]:
    """Palavras da pergunta que valem para a busca textual, sem as genéricas."""
    palavras = re.findall(r"[0-9A-Za-zÀ-ÿ]+", consulta)
    uteis = [p for p in palavras if len(p) > 1 and _sem_acento(p).lower() not in TERMOS_GENERICOS]
    return uteis or palavras


# --------------------------------------------------------------------------
# Busca textual
# --------------------------------------------------------------------------

def buscar_textual(conn: psycopg.Connection, consulta: str, filtros: Filtros | None = None,
                   limite: int = CANDIDATOS) -> list[Resultado]:
    """Trechos que contêm as palavras da pergunta.

    Primeiro exige todas as palavras; se vierem poucos trechos, completa com os que
    contêm ao menos uma delas.
    """
    termos = " ".join(termos_da_consulta(consulta))
    if not termos.strip():
        return []
    condicoes, valores = (filtros or Filtros()).sql()
    resultados: list[Resultado] = []
    vistos: set[int] = set()
    expressoes = (
        "plainto_tsquery('portuguese', %s)",
        "replace(plainto_tsquery('portuguese', %s)::text, ' & ', ' | ')::tsquery",
    )
    for expressao in expressoes:
        if len(resultados) >= limite:
            break
        linhas = conn.execute(
            f"SELECT {_COLUNAS} {_JUNCOES} CROSS JOIN (SELECT {expressao} AS q) x "
            f"WHERE x.q::text <> '' AND t.busca @@ x.q AND {condicoes} "
            "ORDER BY ts_rank(t.busca, x.q, 1) DESC, t.id LIMIT %s",
            (termos, *valores, limite),
        ).fetchall()
        for linha in linhas:
            if linha[0] not in vistos and len(resultados) < limite:
                vistos.add(linha[0])
                resultados.append(_montar(linha))
    for posicao, r in enumerate(resultados, start=1):
        r.posicao_textual = posicao
        r.origem = ["textual"]
    return resultados


# --------------------------------------------------------------------------
# Busca vetorial
# --------------------------------------------------------------------------

def vetor_para_sql(vetor) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vetor) + "]"


def buscar_vetorial(conn: psycopg.Connection, vetor, filtros: Filtros | None = None,
                    limite: int = CANDIDATOS) -> list[Resultado]:
    """Trechos com o significado mais próximo do vetor da pergunta (distância de cosseno)."""
    filtros = filtros or Filtros()
    condicoes, valores = filtros.sql()
    # Com filtro de companhia o universo é pequeno: a distância é calculada para todos os
    # trechos do filtro (o "+ 0" impede o uso do índice aproximado), o que é exato e rápido.
    distancia = "(e.embedding <=> %s::vector) + 0" if filtros.seletivo else "e.embedding <=> %s::vector"
    with conn.transaction():
        if not filtros.seletivo:
            conn.execute(f"SET LOCAL hnsw.ef_search = {max(100, limite * 4)}")
            if filtros.fontes or filtros.categorias or filtros.data_inicial or filtros.data_final:
                # Com filtro, o índice continua procurando até completar o limite (pgvector 0.8+).
                try:
                    with conn.transaction():
                        conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
                except psycopg.Error:
                    pass
        linhas = conn.execute(
            f"SELECT {_COLUNAS} {_JUNCOES} JOIN trecho_embedding e ON e.trecho_id = t.id "
            f"WHERE {condicoes} ORDER BY {distancia} LIMIT %s",
            (*valores, vetor_para_sql(vetor), limite),
        ).fetchall()
    resultados = [_montar(linha) for linha in linhas]
    for posicao, r in enumerate(resultados, start=1):
        r.posicao_vetorial = posicao
        r.origem = ["vetorial"]
    return resultados


# --------------------------------------------------------------------------
# Busca pelo título do documento
# --------------------------------------------------------------------------

def buscar_por_titulo(conn: psycopg.Connection, consulta: str, vetor=None, filtros: Filtros | None = None,
                      limite: int = CANDIDATOS) -> list[Resultado]:
    """Trechos de documentos cujo título (ou seção) contém alguma palavra da pergunta.

    O texto de um trecho nem sempre repete o assunto da seção a que pertence: um trecho da
    seção "Fatores de risco" pode não conter a palavra "risco". Esta lista traz os trechos
    dessas seções, do mais próximo da pergunta para o menos (pelo significado, quando há
    vetor; senão, pelas palavras).
    """
    termos = " ".join(termos_da_consulta(consulta))
    if not termos.strip():
        return []
    condicoes, valores = (filtros or Filtros()).sql()
    consulta_sql = "(SELECT replace(plainto_tsquery('portuguese', %s)::text, ' & ', ' | ')::tsquery AS q) x"
    if vetor is not None:
        # O "+ 0" faz a distância ser calculada só para os trechos já filtrados pelo título.
        juncao, ordem, extras = ("JOIN trecho_embedding e ON e.trecho_id = t.id",
                                 "(e.embedding <=> %s::vector) + 0, t.id", [vetor_para_sql(vetor)])
    else:
        juncao, ordem, extras = "", "ts_rank(t.busca, x.q, 1) DESC, ts_rank(d.busca_titulo, x.q) DESC, t.id", []
    linhas = conn.execute(
        f"SELECT {_COLUNAS} {_JUNCOES} {juncao} CROSS JOIN {consulta_sql} "
        f"WHERE x.q::text <> '' AND d.busca_titulo @@ x.q AND {condicoes} ORDER BY {ordem} LIMIT %s",
        (termos, *valores, *extras, limite),
    ).fetchall()
    resultados = [_montar(linha) for linha in linhas]
    for posicao, r in enumerate(resultados, start=1):
        r.posicao_titulo = posicao
        r.origem = ["titulo"]
    return resultados


# --------------------------------------------------------------------------
# Fusão e redução de repetições
# --------------------------------------------------------------------------

def fundir(textual: list[Resultado], vetorial: list[Resultado], constante: int = CONSTANTE_RRF,
           pesos: tuple[float, float] = PESOS, por_titulo: list[Resultado] | None = None,
           peso_titulo: float = PESO_TITULO) -> list[Resultado]:
    """Junta as listas: cada trecho soma peso / (constante + posição) em cada lista em que aparece.

    `pesos` dá a importância da lista por palavras e da lista por significado, nessa ordem;
    `por_titulo` é a lista opcional dos trechos cujo documento tem o assunto no título.
    """
    por_id: dict[int, Resultado] = {}
    for lista, campo, nome, peso in ((textual, "posicao_textual", "textual", pesos[0]),
                                     (vetorial, "posicao_vetorial", "vetorial", pesos[1]),
                                     (por_titulo or [], "posicao_titulo", "titulo", peso_titulo)):
        for posicao, r in enumerate(lista, start=1):
            atual = por_id.setdefault(r.trecho_id, r)
            setattr(atual, campo, posicao)
            atual.pontuacao += peso / (constante + posicao)
            if nome not in atual.origem:
                atual.origem.append(nome)
    return sorted(por_id.values(), key=lambda r: (-r.pontuacao, r.trecho_id))


def impressao(texto: str) -> str:
    """O trecho inteiro sem números, acentos ou pontuação, para reconhecer repetições.

    Usa o texto todo, e não só o começo: fatos relevantes e comunicados de uma companhia
    começam com o mesmo cabeçalho (nome, CNPJ, NIRE) e seriam confundidos entre si.
    """
    base = re.sub(r"[^a-z ]+", " ", _sem_acento(texto).lower())
    return " ".join(base.split())


def anos_da_consulta(consulta: str) -> set[int]:
    """Anos citados na pergunta, como em "demonstrações de 2024"."""
    return {int(a) for a in re.findall(r"\b(20[0-9]{2})\b", consulta)}


def _preferido(candidato: Resultado, atual: Resultado, anos: set[int]) -> bool:
    """Entre dois trechos quase iguais, prefere o do ano citado na pergunta; senão, o mais recente."""
    def ano(r: Resultado) -> int | None:
        return r.dt_referencia.year if r.dt_referencia else None

    if anos and (ano(candidato) in anos) != (ano(atual) in anos):
        return ano(candidato) in anos
    return (candidato.dt_referencia or dt.date.min) > (atual.dt_referencia or dt.date.min)


def reduzir_repeticoes(resultados: list[Resultado], limite: int,
                       maximo_por_documento: int = MAXIMO_POR_DOCUMENTO, anos: set[int] | None = None) -> list[Resultado]:
    """Mantém um só trecho de cada grupo de quase iguais da mesma companhia e limita por documento.

    Entre trechos quase iguais, fica o do ano citado na pergunta ou, sem ano, o do documento
    mais recente, na posição do mais bem colocado.
    """
    anos = anos or set()
    grupos: dict[tuple[int, str], Resultado] = {}
    ordem: list[tuple[int, str]] = []
    for r in resultados:
        chave = (r.companhia_id, impressao(r.texto))
        if chave not in grupos:
            grupos[chave] = r
            ordem.append(chave)
            continue
        escolhido = grupos[chave]
        omitidos = escolhido.semelhantes_omitidos + 1
        if _preferido(r, escolhido, anos):
            r.pontuacao = escolhido.pontuacao
            r.origem = sorted(set(r.origem) | set(escolhido.origem))
            outro, grupos[chave] = escolhido, r
        else:
            outro = r
        mantido = grupos[chave]
        # O grupo fica com a melhor posição que qualquer um dos seus trechos teve em cada lista.
        for campo in ("posicao_textual", "posicao_vetorial", "posicao_titulo"):
            posicoes = [p for p in (getattr(mantido, campo), getattr(outro, campo)) if p]
            setattr(mantido, campo, min(posicoes) if posicoes else None)
        mantido.semelhantes_omitidos = omitidos

    saida: list[Resultado] = []
    por_documento: dict[int, int] = {}
    for chave in ordem:
        r = grupos[chave]
        if por_documento.get(r.documento_id, 0) >= maximo_por_documento:
            continue
        por_documento[r.documento_id] = por_documento.get(r.documento_id, 0) + 1
        saida.append(r)
        if len(saida) >= limite:
            break
    return saida


# --------------------------------------------------------------------------
# Busca completa
# --------------------------------------------------------------------------

def buscar(conn: psycopg.Connection, consulta: str, vetor=None, filtros: Filtros | None = None,
           limite: int = 8, candidatos: int = CANDIDATOS, por_palavras: bool = True,
           constante: int = CONSTANTE_RRF, pesos: tuple[float, float] = PESOS,
           com_titulo: bool = True, medir=None) -> list[Resultado]:
    """Busca híbrida quando o vetor da pergunta é informado; sem ele, somente textual.

    Com `por_palavras=False` e um vetor, devolve somente a lista da busca por significado.
    `medir` é opcional: uma função que recebe o nome de cada lista e devolve um gerenciador de
    contexto, usada para medir o tempo de cada uma (rastreamento).
    """
    medir = medir or (lambda nome: nullcontext())
    textual, vetorial, titulo = [], [], []
    if por_palavras:
        with medir("busca por palavras"):
            textual = buscar_textual(conn, consulta, filtros, candidatos)
    if vetor is not None:
        with medir("busca por significado"):
            vetorial = buscar_vetorial(conn, vetor, filtros, candidatos)
    if por_palavras and com_titulo:
        with medir("busca pelo título"):
            titulo = buscar_por_titulo(conn, consulta, vetor, filtros, candidatos)
    with medir("fusão e remoção de repetidos"):
        fundidos = fundir(textual, vetorial, constante, pesos, titulo)
        return reduzir_repeticoes(fundidos, limite, anos=anos_da_consulta(consulta))


def identificar_companhias(conn: psycopg.Connection, termos: list[str]) -> list[tuple[int, str]]:
    """Resolve códigos CVM, CNPJs ou partes do nome para (id, denominação)."""
    encontrados: dict[int, str] = {}
    for termo in termos:
        digitos = "".join(c for c in termo if c.isdigit())
        if digitos and digitos == termo.strip():
            linhas = conn.execute(
                "SELECT id, denominacao FROM companhia WHERE cd_cvm = %s OR cnpj = %s",
                (int(digitos) if len(digitos) <= 9 else None, digitos),
            ).fetchall()
        else:
            linhas = conn.execute(
                "SELECT c.id, c.denominacao FROM companhia c "
                "WHERE (c.denominacao ILIKE %s OR c.nome_comercial ILIKE %s) "
                "AND EXISTS (SELECT 1 FROM documento_texto d WHERE d.companhia_id = c.id) "
                "ORDER BY c.ativa DESC, c.denominacao",
                (f"%{termo}%", f"%{termo}%"),
            ).fetchall()
        for identificador, nome in linhas:
            encontrados[identificador] = nome
    return list(encontrados.items())
