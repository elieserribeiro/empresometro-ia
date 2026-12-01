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
            pontos=[{"periodo": str(d.year), "valor": float(v) if v is not None else None} for d, v in historico],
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
