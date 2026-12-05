"""Área administrativa: rotas de acompanhamento, protegidas por senha.

Quatro rotas, todas sob /v1/admin e todas somente de leitura:
- GET /v1/admin/uso         perguntas, custo, tempo e qualidade no período, com a série por dia
- GET /v1/admin/perguntas   as perguntas mais recentes do registro
- GET /v1/admin/bases       situação das bases de dados: últimas cargas, volumes e alertas de qualidade
- GET /v1/admin/avaliacoes  último resultado e histórico das rodadas de avaliação

A senha vem da variável EMPRESOMETRO_ADMIN_SENHA e é enviada pelo painel no cabeçalho X-Admin-Senha.
Sem a variável definida, a área fica desligada (as rotas respondem 503). A senha nunca é devolvida
nem gravada no registro.
"""

from __future__ import annotations

import hmac
import os
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Query

from ..agentes import rastreio, registro, rodadas

FUSO = "America/Sao_Paulo"
TAMANHO_MINIMO_DA_SENHA = 8
# Tabelas grandes: a contagem exata leva segundos, então vale a estimativa que o próprio banco mantém.
TABELAS_ESTIMADAS = {
    "demonstracao_linha": "Linhas de demonstrações",
    "indicador_valor": "Valores de indicadores",
    "trecho": "Trechos de documentos",
    "trecho_embedding": "Trechos com vetor de busca",
}
FILTROS = {
    "todas": "true",
    "recusadas": "bloqueada",
    "erros": "erro IS NOT NULL",
    "reprovadas": "auditoria_aprovada IS FALSE",
    "reescritas": "tentativas > 1",
}


def senha_configurada() -> str | None:
    senha = (os.environ.get("EMPRESOMETRO_ADMIN_SENHA") or "").strip()
    return senha if len(senha) >= TAMANHO_MINIMO_DA_SENHA else None


def exigir_senha(x_admin_senha: str | None = Header(default=None)) -> None:
    """Confere a senha do cabeçalho. Sem senha configurada, a área administrativa não existe."""
    esperada = senha_configurada()
    if esperada is None:
        raise HTTPException(status_code=503, detail=(
            "Área administrativa desligada. Defina EMPRESOMETRO_ADMIN_SENHA no arquivo .env, com ao menos "
            f"{TAMANHO_MINIMO_DA_SENHA} caracteres, e suba a API de novo."))
    # Espaços no começo ou no fim não contam: é comum virem junto ao copiar e colar.
    recebida = (x_admin_senha or "").strip()
    # Comparação em tempo constante, para o tempo de resposta não revelar quantos caracteres estão certos.
    if not recebida or not hmac.compare_digest(recebida.encode("utf-8"), esperada.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Senha incorreta.")


def _numero(valor):
    return float(valor) if valor is not None else None


def uso(conn: psycopg.Connection, dias: int = 30) -> dict:
    """Totais do período e a série por dia, no horário de Brasília."""
    resumo = registro.resumo(conn, dias)
    retidas = conn.execute(
        "SELECT count(*) FROM consulta_registro WHERE criado_em >= now() - make_interval(days => %s) "
        "AND jsonb_typeof(ressalvas -> 'conteudo_indevido') = 'array' "
        "AND jsonb_array_length(ressalvas -> 'conteudo_indevido') > 0", (dias,)).fetchone()[0]
    por_dia = conn.execute(
        f"""
        SELECT (criado_em AT TIME ZONE '{FUSO}')::date AS dia, count(*),
               count(*) FILTER (WHERE bloqueada), count(*) FILTER (WHERE erro IS NOT NULL),
               coalesce(sum(custo_usd), 0),
               percentile_cont(0.5) WITHIN GROUP (ORDER BY segundos) FILTER (WHERE chamadas > 0)
        FROM consulta_registro WHERE criado_em >= now() - make_interval(days => %s)
        GROUP BY 1 ORDER BY 1
        """, (dias,)).fetchall()
    por_origem = conn.execute(
        "SELECT origem, count(*) FROM consulta_registro WHERE criado_em >= now() - make_interval(days => %s) "
        "GROUP BY 1 ORDER BY 2 DESC, 1", (dias,)).fetchall()
    return {
        **resumo, "retidas": retidas, "prazo_de_guarda_dias": registro.prazo_em_dias(),
        "por_dia": [{"dia": d.isoformat(), "perguntas": n, "recusadas": r, "erros": e, "custo_usd": _numero(c),
                     "segundos_mediana": _numero(s)} for d, n, r, e, c, s in por_dia],
        "por_origem": [{"origem": o, "perguntas": n} for o, n in por_origem],
    }


def perguntas(conn: psycopg.Connection, limite: int = 50, filtro: str = "todas") -> list[dict]:
    """As perguntas mais recentes, com o começo da análise. `filtro` escolhe um recorte."""
    condicao = FILTROS[filtro]      # só as chaves conhecidas chegam aqui (validadas na rota)
    colunas = ("id", "criado_em", "origem", "pergunta", "titulo", "tipo", "companhia", "bloqueada", "erro",
               "auditoria_aprovada", "tentativas", "segundos", "tokens_entrada", "tokens_saida", "custo_usd",
               "rastro_id")
    linhas = conn.execute(
        f"SELECT {', '.join(colunas)}, left(analise, 400), ressalvas FROM consulta_registro WHERE {condicao} "
        "ORDER BY criado_em DESC, id DESC LIMIT %s", (max(1, min(limite, 200)),)).fetchall()
    resultado = []
    # O endereço só é consultado se alguma pergunta da lista tem rastro.
    base = rastreio.endereco_dos_rastros() if any(linha[len(colunas) - 1] for linha in linhas) else None
    for linha in linhas:
        item = dict(zip(colunas, linha))
        rastro = item.pop("rastro_id")
        item["rastro"] = base + rastro if base and rastro else None
        item["criado_em"] = item["criado_em"].isoformat()
        item["segundos"], item["custo_usd"] = _numero(item["segundos"]), _numero(item["custo_usd"])
        item["analise"], item["ressalvas"] = linha[-2], linha[-1]
        resultado.append(item)
    return resultado


def _estimativa(conn: psycopg.Connection, tabela: str) -> int | None:
    """Linhas aproximadas de uma tabela e das suas partições, pela estatística do banco.

    Devolve None quando a tabela nunca foi analisada (o banco ainda não tem a estimativa).
    """
    valores = [v for (v,) in conn.execute(
        """
        SELECT c.reltuples FROM pg_class c
        WHERE c.oid = to_regclass(%s)
           OR c.oid IN (SELECT inhrelid FROM pg_inherits WHERE inhparent = to_regclass(%s))
        """, (tabela, tabela)).fetchall()]
    conhecidos = [v for v in valores if v is not None and v >= 0]
    return int(sum(conhecidos)) if conhecidos else None


def bases(conn: psycopg.Connection) -> dict:
    """Situação das bases: quando cada fonte foi carregada pela última vez, volumes e alertas."""
    cargas = conn.execute(
        "SELECT fonte, count(*), max(baixado_em), max(modificado_na_fonte), coalesce(sum(linhas), 0) "
        "FROM carga_arquivo GROUP BY fonte ORDER BY max(baixado_em) DESC NULLS LAST, fonte").fetchall()
    companhias = conn.execute("SELECT count(*), count(*) FILTER (WHERE ativa) FROM companhia").fetchone()
    documentos = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE vigente), max(dt_referencia), max(dt_recebimento) FROM documento"
    ).fetchone()
    series = conn.execute(
        """
        SELECT s.fonte, s.codigo, s.nome, s.periodicidade, max(v.data), count(v.data)
        FROM serie_macro s LEFT JOIN serie_macro_valor v ON v.serie_id = s.id
        GROUP BY s.id ORDER BY max(v.data) NULLS FIRST, s.fonte, s.codigo
        """).fetchall()
    alertas = conn.execute("SELECT tipo, count(*), max(criado_em) FROM alerta_qualidade GROUP BY tipo ORDER BY 2 DESC").fetchall()
    com_documentos = conn.execute("SELECT count(DISTINCT companhia_id) FROM documento_texto").fetchone()[0]
    data = lambda v: v.isoformat() if v is not None else None  # noqa: E731
    return {
        "cargas": [{"fonte": f, "arquivos": n, "ultima_carga": data(b), "modificado_na_fonte": data(m),
                    "linhas": int(l)} for f, n, b, m, l in cargas],
        "companhias": {"total": companhias[0], "ativas": companhias[1], "com_documentos_de_texto": com_documentos},
        "demonstracoes": {"documentos": documentos[0], "vigentes": documentos[1],
                          "ultima_data_de_referencia": data(documentos[2]), "ultimo_recebimento": data(documentos[3])},
        "volumes": [{"tabela": t, "nome": nome, "linhas_aproximadas": _estimativa(conn, t)}
                    for t, nome in TABELAS_ESTIMADAS.items()],
        "series": [{"fonte": f, "codigo": c, "nome": n, "periodicidade": p, "ultima_data": data(u), "valores": q}
                   for f, c, n, p, u, q in series],
        "alertas": [{"tipo": t, "quantidade": n, "gerado_em": data(g)} for t, n, g in alertas],
    }


def avaliacoes(conn: psycopg.Connection, limite: int = 10) -> dict:
    """As rodadas de avaliação mais recentes de cada tipo; a primeira de cada lista é a última rodada."""
    historico = rodadas.historico(conn, limite)
    for lista in historico.values():
        for rodada in lista:
            rodada["criado_em"] = rodada["criado_em"].isoformat()
    return historico


def criar_rotas(conexao) -> APIRouter:
    """As rotas administrativas. `conexao` é o gerenciador de contexto que abre a conexão com o banco."""
    rotas = APIRouter(prefix="/v1/admin", tags=["administração"], dependencies=[Depends(exigir_senha)])

    @rotas.get("/uso")
    def rota_uso(dias: int = Query(30, ge=1, le=365)) -> dict:
        with conexao() as conn:
            return uso(conn, dias)

    @rotas.get("/perguntas")
    def rota_perguntas(limite: int = Query(50, ge=1, le=200),
                       filtro: Literal["todas", "recusadas", "erros", "reprovadas", "reescritas"] = "todas") -> list[dict]:
        with conexao() as conn:
            return perguntas(conn, limite, filtro)

    @rotas.get("/bases")
    def rota_bases() -> dict:
        with conexao() as conn:
            return bases(conn)

    @rotas.get("/avaliacoes")
    def rota_avaliacoes(limite: int = Query(10, ge=1, le=50)) -> dict:
        with conexao() as conn:
            return avaliacoes(conn, limite)

    return rotas
