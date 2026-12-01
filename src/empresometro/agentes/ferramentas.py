"""Ferramentas determinísticas dos agentes: consultas prontas ao banco e a busca nos documentos.

O modelo de linguagem nunca escreve SQL nem calcula números. Ele só diz qual companhia
e qual assunto; as consultas abaixo são fixas e os valores já saem formatados.
"""

from __future__ import annotations

import re
import unicodedata

import psycopg

from ..documentos import busca
from .contratos import Fonte, Grafico, IndicadorPainel, Tabela
from .formato import formatar

# Indicadores do raio-X, por tipo de companhia, na ordem em que aparecem no painel.
INDICADORES_DO_RAIO_X = {
    "COMUM": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_EBITDA", "MARGEM_LIQUIDA", "ROE",
              "DIVIDA_LIQUIDA_EBITDA", "LIQUIDEZ_CORRENTE", "FLUXO_CAIXA_OPERACIONAL"],
    "BANCO": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_LIQUIDA", "ROE", "INDICE_EFICIENCIA",
              "ALAVANCAGEM", "INDICE_BASILEIA", "INADIMPLENCIA"],
    "SEGURADORA": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_LIQUIDA", "ROE", "LIQUIDEZ_CORRENTE",
                   "ENDIVIDAMENTO_GERAL"],
}
EXERCICIOS_NO_HISTORICO = 5
MINIMO_PARA_MEDIANA = 5       # companhias do setor necessárias para mostrar a mediana
PALAVRAS_SOCIETARIAS = {"sa", "s", "a", "cia", "companhia", "holding", "participacoes", "do", "da", "de", "e",
                        "em", "recuperacao", "judicial", "brasil", "banco", "grupo"}


def _normalizar(texto: str) -> str:
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


def identificar_companhia(conn: psycopg.Connection, mencao: str) -> list[dict]:
    """Companhias cujo nome combina com a menção, da mais provável para a menos.

    Ordem: mais palavras da menção encontradas no nome; depois ativas; depois o maior ativo total.
    """
    alvo = _normalizar(mencao)
    palavras = [p for p in alvo.split() if p not in PALAVRAS_SOCIETARIAS] or alvo.split()
    if not palavras:
        return []
    linhas = conn.execute(
        """
        SELECT c.id, c.cd_cvm, c.denominacao, c.nome_comercial, c.ativa, c.situacao_emissor,
               s.nome_cvm, s.setor_base,
               (SELECT v.valor FROM indicador_valor v
                 WHERE v.companhia_id = c.id AND v.codigo = 'ATIVO_TOTAL' AND v.periodo = 'ANUAL'
                 ORDER BY v.dt_referencia DESC LIMIT 1) AS ativo_total
        FROM companhia c LEFT JOIN setor s ON s.id = c.setor_id
        """
    ).fetchall()
    candidatas = []
    for (cid, cd_cvm, denominacao, comercial, ativa, situacao, setor, setor_base, ativo) in linhas:
        nome = _normalizar(f"{denominacao} {comercial or ''}")
        termos = set(nome.split())
        # Palavra inteira vale 2; começo de palavra vale 1 ("petro" em "petrobras").
        notas = [2 if p in termos else 1 if len(p) >= 4 and any(t.startswith(p) for t in termos) else 0
                 for p in palavras]
        pontos = sum(notas)
        if all(notas):
            candidatas.append({
                "id": cid, "cd_cvm": cd_cvm, "denominacao": denominacao, "ativa": ativa,
                "situacao_emissor": situacao, "setor": setor, "setor_base": setor_base,
                "_ordem": (-pontos, not ativa, -(float(ativo) if ativo is not None else 0.0), denominacao),
            })
    candidatas.sort(key=lambda c: c["_ordem"])
    for c in candidatas:
        del c["_ordem"]
    return candidatas


def raio_x(conn: psycopg.Connection, companhia: dict) -> dict:
    """Indicadores-chave da companhia: histórico anual, últimos 12 meses e mediana do setor."""
    cid = companhia["id"]
    plano = conn.execute(
        "SELECT plano FROM indicador_valor WHERE companhia_id = %s AND periodo = 'ANUAL' "
        "ORDER BY dt_referencia DESC LIMIT 1", (cid,)
    ).fetchone()
    if plano is None:
        return {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "alertas": [
            "A companhia não tem demonstrações anuais na janela de dados; não há indicadores calculados."], "periodo": None}
    codigos = INDICADORES_DO_RAIO_X.get(plano[0], INDICADORES_DO_RAIO_X["COMUM"])
    catalogo = {
        codigo: (nome, unidade) for codigo, nome, unidade in conn.execute(
            "SELECT codigo, nome, unidade FROM indicador WHERE codigo = ANY(%s)", (codigos,)).fetchall()
    }
    valores = conn.execute(
        "SELECT codigo, periodo, dt_referencia, valor, escopo FROM indicador_valor "
        "WHERE companhia_id = %s AND codigo = ANY(%s) ORDER BY dt_referencia",
        (cid, codigos),
    ).fetchall()
    anuais = sorted({d for _, periodo, d, _, _ in valores if periodo == "ANUAL"})[-EXERCICIOS_NO_HISTORICO:]
    ultimo_anual = anuais[-1]
    doze_meses = [d for _, periodo, d, v, _ in valores if periodo == "12M" and v is not None and d > ultimo_anual]
    ultimo_12m = max(doze_meses) if doze_meses else None
    por_chave = {(codigo, periodo, d): v for codigo, periodo, d, v, _ in valores}
    escopo = next((e for _, periodo, d, _, e in valores if periodo == "ANUAL" and d == ultimo_anual), None)

    medianas = {}
    if companhia.get("setor_base"):
        medianas = {
            codigo: (mediana, quantidade) for codigo, mediana, quantidade in conn.execute(
                """
                SELECT v.codigo, percentile_cont(0.5) WITHIN GROUP (ORDER BY v.valor), count(*)
                FROM indicador_valor v
                JOIN companhia c ON c.id = v.companhia_id JOIN setor s ON s.id = c.setor_id
                JOIN indicador i ON i.codigo = v.codigo
                WHERE s.setor_base = %s AND v.periodo = 'ANUAL' AND v.dt_referencia = %s
                  AND v.codigo = ANY(%s) AND v.valor IS NOT NULL AND i.unidade <> 'R$'
                GROUP BY v.codigo
                """, (companhia["setor_base"], ultimo_anual, codigos)).fetchall()
        }

    indicadores, graficos = [], []
    referencia, periodo_ref = (ultimo_12m, "12M") if ultimo_12m else (ultimo_anual, "ANUAL")
    for codigo in codigos:
        if codigo not in catalogo:
            continue
        nome, unidade = catalogo[codigo]
        historico = [(d, por_chave.get((codigo, "ANUAL", d))) for d in anuais]
        if all(v is None for _, v in historico):
            continue
        # O cartão mostra os últimos 12 meses quando existem; senão, o último exercício.
        valor, data, periodo = por_chave.get((codigo, periodo_ref, referencia)), referencia, periodo_ref
        if valor is None:
            valor, data, periodo = por_chave.get((codigo, "ANUAL", ultimo_anual)), ultimo_anual, "ANUAL"
        mediana, quantidade = medianas.get(codigo, (None, 0))
        if quantidade < MINIMO_PARA_MEDIANA:
            mediana = None
        indicadores.append(IndicadorPainel(
            codigo=codigo, nome=nome, unidade=unidade, periodo=periodo, data=data.isoformat(),
            valor=float(valor) if valor is not None else None, texto=formatar(valor, unidade),
            mediana_setor=float(mediana) if mediana is not None else None,
            texto_mediana=formatar(mediana, unidade) if mediana is not None else None,
        ))
        graficos.append(Grafico(
            tipo="barras", titulo=nome, unidade=unidade,
            pontos=[{"rotulo": str(d.year), "valor": float(v) if v is not None else None} for d, v in historico],
        ))

    tabela = Tabela(
        titulo="Histórico anual", colunas=["Indicador"] + [str(d.year) for d in anuais],
        linhas=[[catalogo[c][0]] + [formatar(por_chave.get((c, "ANUAL", d)), catalogo[c][1]) for d in anuais]
                for c in codigos if c in catalogo and any(por_chave.get((c, "ANUAL", d)) is not None for d in anuais)],
    )
    alertas = [detalhe for (detalhe,) in conn.execute(
        "SELECT DISTINCT detalhe FROM alerta_qualidade WHERE companhia_id = %s ORDER BY 1 LIMIT 5", (cid,)).fetchall()]
    base = {"con": "consolidadas", "ind": "individuais"}.get((escopo or "").lower(), "padronizadas")
    fonte = Fonte(
        id="F1", tipo="indicadores", data=referencia.isoformat(),
        descricao=f"Indicadores calculados pelo Empresômetro IA a partir das demonstrações {base} "
                  f"(DFP e ITR) enviadas à CVM por {companhia['denominacao']}.",
        link="https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp",
    )
    periodo = f"Exercícios de {anuais[0].year} a {anuais[-1].year}" + (
        f" e 12 meses até {ultimo_12m:%d/%m/%Y}" if ultimo_12m else "")
    return {"indicadores": indicadores, "graficos": graficos[:4], "tabelas": [tabela], "fontes": [fonte],
            "alertas": alertas, "periodo": periodo}


def _fonte_dos_indicadores(descricao: str, data) -> Fonte:
    return Fonte(id="F1", tipo="indicadores", data=data.isoformat() if data else None, descricao=descricao,
                 link="https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp")


def _nomes_dos_indicadores(conn: psycopg.Connection, codigos: list[str]) -> dict[str, tuple[str, str]]:
    return {codigo: (nome, unidade) for codigo, nome, unidade in conn.execute(
        "SELECT codigo, nome, unidade FROM indicador WHERE codigo = ANY(%s)", (codigos,)).fetchall()}


def comparar(conn: psycopg.Connection, companhias: list[dict], codigos: list[str] | None = None) -> dict:
    """Indicadores de várias companhias lado a lado, no último exercício anual comum a todas."""
    ids = [c["id"] for c in companhias]
    if not codigos:
        plano = conn.execute(
            "SELECT plano FROM indicador_valor WHERE companhia_id = %s AND periodo = 'ANUAL' "
            "ORDER BY dt_referencia DESC LIMIT 1", (ids[0],)).fetchone()
        codigos = INDICADORES_DO_RAIO_X.get(plano[0] if plano else "COMUM", INDICADORES_DO_RAIO_X["COMUM"])
    catalogo = _nomes_dos_indicadores(conn, codigos)
    codigos = [c for c in codigos if c in catalogo]
    data = conn.execute(
        "SELECT dt_referencia FROM indicador_valor WHERE companhia_id = ANY(%s) AND periodo = 'ANUAL' "
        "AND valor IS NOT NULL GROUP BY dt_referencia HAVING count(DISTINCT companhia_id) = %s "
        "ORDER BY dt_referencia DESC LIMIT 1", (ids, len(ids))).fetchone()
    if data is None or not codigos:
        return {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "periodo": None, "alertas": [
            "As companhias não têm um exercício anual em comum na janela de dados; não é possível comparar."]}
    data = data[0]
    valores = {(cid, codigo): valor for cid, codigo, valor in conn.execute(
        "SELECT companhia_id, codigo, valor FROM indicador_valor WHERE companhia_id = ANY(%s) AND codigo = ANY(%s) "
        "AND periodo = 'ANUAL' AND dt_referencia = %s", (ids, codigos, data)).fetchall()}
    nomes = [c["denominacao"] for c in companhias]
    tabela = Tabela(
        titulo=f"Comparação no exercício de {data.year}", colunas=["Indicador"] + nomes,
        linhas=[[catalogo[codigo][0]] + [formatar(valores.get((cid, codigo)), catalogo[codigo][1]) for cid in ids]
                for codigo in codigos],
    )
    graficos = [
        Grafico(tipo="barras", titulo=catalogo[codigo][0], unidade=catalogo[codigo][1], pontos=[
            {"rotulo": nome, "valor": float(valores[(cid, codigo)]) if valores.get((cid, codigo)) is not None else None}
            for cid, nome in zip(ids, nomes)])
        for codigo in codigos[:4]
    ]
    fonte = _fonte_dos_indicadores(
        "Indicadores calculados pelo Empresômetro IA a partir das demonstrações (DFP) enviadas à CVM por "
        + ", ".join(nomes) + ".", data)
    alertas = []
    setores = {c.get("setor_base") for c in companhias}
    if len(setores) > 1:
        alertas.append("As companhias são de setores diferentes; parte das diferenças vem da natureza de cada negócio.")
    return {"indicadores": [], "graficos": graficos, "tabelas": [tabela], "fontes": [fonte], "alertas": alertas,
            "periodo": f"Exercício de {data.year}"}


def identificar_setor(conn: psycopg.Connection, mencao: str) -> list[str]:
    """Setores (setor-base) cujo nome combina com a menção, do mais provável para o menos."""
    palavras = [p for p in _normalizar(mencao).split() if len(p) > 2 and p not in {"setor", "empresas", "companhias"}]
    if not palavras:
        return []
    pontuados = []
    for (setor,) in conn.execute("SELECT DISTINCT setor_base FROM setor ORDER BY 1").fetchall():
        termos = _normalizar(setor).split()
        # Palavra inteira vale 2; mesmo começo vale 1 ("eletrico" e "eletrica", "bancos" e "banco").
        notas = [2 if p in termos else 1 if len(p) >= 4 and any(t[:5] == p[:5] for t in termos) else 0
                 for p in palavras]
        if any(notas):
            pontuados.append((-sum(notas), len(termos), setor))
    return [setor for _, _, setor in sorted(pontuados)]


def ranking(conn: psycopg.Connection, setor_base: str, codigo: str | None = None, ordem: str = "maior",
            limite: int = 10) -> dict:
    """As companhias ativas de um setor ordenadas por um indicador, no último exercício com dados."""
    codigo = codigo or "ROE"
    catalogo = _nomes_dos_indicadores(conn, [codigo])
    vazio = {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "periodo": None}
    if codigo not in catalogo:
        return {**vazio, "alertas": [f"Indicador desconhecido: {codigo}."]}
    nome, unidade = catalogo[codigo]
    base = ("FROM indicador_valor v JOIN companhia c ON c.id = v.companhia_id JOIN setor s ON s.id = c.setor_id "
            "WHERE s.setor_base = %s AND c.ativa AND v.codigo = %s AND v.periodo = 'ANUAL' AND v.valor IS NOT NULL")
    data = conn.execute(
        f"SELECT v.dt_referencia {base} GROUP BY 1 HAVING count(*) >= 3 ORDER BY 1 DESC LIMIT 1",
        (setor_base, codigo)).fetchone()
    if data is None:
        return {**vazio, "alertas": [f"Não há companhias suficientes do setor {setor_base} com {nome} calculado."]}
    data = data[0]
    sentido = "DESC" if ordem == "maior" else "ASC"
    linhas = conn.execute(
        f"SELECT c.denominacao, v.valor {base} AND v.dt_referencia = %s ORDER BY v.valor {sentido}, c.denominacao",
        (setor_base, codigo, data)).fetchall()
    ordenados = sorted(float(v) for _, v in linhas)
    meio = len(ordenados) // 2
    mediana = ordenados[meio] if len(ordenados) % 2 else (ordenados[meio - 1] + ordenados[meio]) / 2
    primeiros = linhas[:limite]
    tabela = Tabela(
        titulo=f"{nome}: {'maiores' if ordem == 'maior' else 'menores'} valores em {setor_base} ({data.year})",
        colunas=["Posição", "Companhia", nome],
        linhas=[[f"{n}º", cia, formatar(valor, unidade)] for n, (cia, valor) in enumerate(primeiros, start=1)],
    )
    grafico = Grafico(tipo="barras", titulo=tabela.titulo, unidade=unidade,
                      pontos=[{"rotulo": cia, "valor": float(valor)} for cia, valor in primeiros])
    fonte = _fonte_dos_indicadores(
        f"Indicadores calculados pelo Empresômetro IA a partir das demonstrações (DFP) enviadas à CVM pelas "
        f"companhias ativas do setor {setor_base}.", data)
    return {"indicadores": [], "graficos": [grafico], "tabelas": [tabela], "fontes": [fonte], "alertas": [],
            "periodo": f"Exercício de {data.year}", "indicador": nome, "companhias_no_setor": len(linhas),
            "mediana": formatar(mediana, unidade)}


def trechos_dos_documentos(conn: psycopg.Connection, companhia: dict, consulta: str, codificar=None,
                           limite: int = 5, caracteres: int = 1200) -> list[Fonte]:
    """Trechos dos documentos da companhia mais próximos da consulta, numerados D1, D2..."""
    vetor = codificar(consulta) if codificar is not None else None
    achados = busca.buscar(conn, consulta, vetor=vetor, filtros=busca.Filtros(companhias=[companhia["id"]]),
                           limite=limite)
    fontes = []
    for numero, r in enumerate(achados, start=1):
        descricao, data = f"{r.categoria or r.fonte}: {r.titulo}", r.dt_referencia
        if r.fonte == "FRE" and data is not None:
            # A data de referência do formulário é o último dia do ano a que ele se refere, que pode
            # estar no futuro; mostra-se o ano do formulário, e não uma data.
            descricao, data = f"Formulário de Referência de {data.year}: {r.titulo}", None
        fontes.append(Fonte(
            id=f"D{numero}", tipo="documento", descricao=descricao,
            data=data.isoformat() if data else None, pagina=r.pagina, link=r.link,
            trecho=" ".join(r.texto.split())[:caracteres],
        ))
    return fontes
