"""Registro das perguntas: o que foi perguntado, o que foi respondido e quanto custou.

Cada pergunta feita pela API ou pela linha de comando vira uma linha em `consulta_registro`, com a
pergunta, a análise, as fontes citadas (sem o texto dos trechos de documentos), o resultado da
auditoria e o consumo do modelo. Uma falha na gravação nunca derruba a resposta ao usuário.

Variáveis de ambiente:
- EMPRESOMETRO_REGISTRO_DIAS: prazo de guarda, em dias (padrão 90; 0 guarda sem prazo);
- EMPRESOMETRO_PRECO_ENTRADA e EMPRESOMETRO_PRECO_SAIDA: preço por milhão de tokens, em dólares,
  quando o modelo não está na tabela abaixo.
"""

from __future__ import annotations

import json
import logging
import os

import psycopg

from .contratos import Resposta

registrador = logging.getLogger(__name__)
PRAZO_PADRAO = 90
# Dólares por milhão de tokens (entrada, saída), conforme a pesquisa de preços de 30/11/2026.
PRECOS = {"gpt-6-luna": (0.10, 0.50), "claude-haiku-5-5": (0.10, 0.50)}


def prazo_em_dias() -> int:
    try:
        return max(0, int(os.environ.get("EMPRESOMETRO_REGISTRO_DIAS", PRAZO_PADRAO)))
    except ValueError:
        return PRAZO_PADRAO


def custo_estimado(modelo: str | None, entrada: int | None, saida: int | None) -> float | None:
    """Custo em dólares pelo preço de tabela; None quando o preço do modelo não é conhecido."""
    if not modelo or entrada is None or saida is None:
        return None
    nome = modelo.split("/")[-1]
    preco = PRECOS.get(nome)
    if preco is None:
        try:
            preco = (float(os.environ["EMPRESOMETRO_PRECO_ENTRADA"]), float(os.environ["EMPRESOMETRO_PRECO_SAIDA"]))
        except (KeyError, ValueError):
            return None
    return round((entrada * preco[0] + saida * preco[1]) / 1_000_000, 6)


def gravar(conn: psycopg.Connection, resposta: Resposta | None, *, origem: str, pergunta: str,
           anteriores: int = 0, erro: str | None = None) -> int | None:
    """Grava uma pergunta e devolve o número do registro; None se a gravação falhou."""
    try:
        r, uso = resposta, (resposta.uso if resposta else {}) or {}
        auditoria, companhia = (r.auditoria if r else None), ((r.companhia if r else None) or {})
        ressalvas = None
        if auditoria is not None and not auditoria.aprovada:
            ressalvas = {"numeros_nao_conferidos": auditoria.numeros_nao_conferidos,
                         "citacoes_invalidas": auditoria.citacoes_invalidas,
                         "conteudo_indevido": auditoria.conteudo_indevido}
        # As fontes entram sem o texto dos trechos: o documento continua no banco e o link aponta para ele.
        fontes = [{k: v for k, v in f.model_dump().items() if k != "trecho" and v is not None}
                  for f in (r.fontes if r else [])]
        with conn.transaction():
            numero = conn.execute(
                """
                INSERT INTO consulta_registro (
                    origem, pergunta, perguntas_anteriores, titulo, tipo, cd_cvm, companhia, consulta_documental,
                    bloqueada, erro, analise, alertas, fontes, auditoria_aprovada, tentativas, ressalvas,
                    modelo, chamadas, tokens_entrada, tokens_saida, segundos, custo_usd, rastro_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (origem[:20], pergunta, anteriores, (r.titulo[:300] if r and r.titulo else None),
                 r.tipo if r else None, companhia.get("cd_cvm"), (companhia.get("denominacao") or "")[:200] or None,
                 r.consulta_documental if r else None, bool(r and r.bloqueada), erro,
                 r.analise if r else None, json.dumps(r.alertas if r else [], ensure_ascii=False),
                 json.dumps(fontes, ensure_ascii=False),
                 auditoria.aprovada if auditoria else None, auditoria.tentativas if auditoria else None,
                 json.dumps(ressalvas, ensure_ascii=False) if ressalvas else None,
                 uso.get("modelo"), uso.get("chamadas"), uso.get("tokens_entrada"), uso.get("tokens_saida"),
                 uso.get("segundos"),
                 custo_estimado(uso.get("modelo"), uso.get("tokens_entrada"), uso.get("tokens_saida")),
                 (str(uso["rastro"])[:64] if uso.get("rastro") else None))
            ).fetchone()[0]
            dias = prazo_em_dias()
            if dias:
                conn.execute("DELETE FROM consulta_registro WHERE criado_em < now() - make_interval(days => %s)", (dias,))
        return numero
    except Exception:  # noqa: BLE001 - o registro é acessório: nunca pode derrubar a resposta
        registrador.exception("Não foi possível gravar o registro da pergunta.")
        return None


def resumo(conn: psycopg.Connection, dias: int = 30) -> dict:
    """Totais do período: perguntas, recusas, erros, aprovação da auditoria, tempo e custo."""
    linha = conn.execute(
        """
        SELECT count(*), count(*) FILTER (WHERE bloqueada), count(*) FILTER (WHERE erro IS NOT NULL),
               count(*) FILTER (WHERE auditoria_aprovada), count(*) FILTER (WHERE auditoria_aprovada IS NOT NULL),
               count(*) FILTER (WHERE tentativas > 1),
               percentile_cont(0.5) WITHIN GROUP (ORDER BY segundos) FILTER (WHERE chamadas > 0),
               percentile_cont(0.95) WITHIN GROUP (ORDER BY segundos) FILTER (WHERE chamadas > 0),
               coalesce(sum(tokens_entrada), 0), coalesce(sum(tokens_saida), 0), sum(custo_usd)
        FROM consulta_registro WHERE criado_em >= now() - make_interval(days => %s)
        """, (dias,)).fetchone()
    por_tipo = conn.execute(
        "SELECT coalesce(tipo, CASE WHEN bloqueada THEN 'recusada' WHEN erro IS NOT NULL THEN 'erro' "
        "ELSE 'não respondida' END), count(*) FROM consulta_registro "
        "WHERE criado_em >= now() - make_interval(days => %s) GROUP BY 1 ORDER BY 2 DESC, 1", (dias,)).fetchall()
    numero = lambda v: float(v) if v is not None else None  # noqa: E731
    return {"dias": dias, "perguntas": linha[0], "recusadas": linha[1], "erros": linha[2],
            "auditadas": linha[4], "aprovadas": linha[3], "reescritas": linha[5],
            "segundos_mediana": numero(linha[6]), "segundos_p95": numero(linha[7]),
            "tokens_entrada": int(linha[8]), "tokens_saida": int(linha[9]), "custo_usd": numero(linha[10]),
            "por_tipo": [{"tipo": t, "perguntas": n} for t, n in por_tipo]}


def ultimas(conn: psycopg.Connection, limite: int = 20) -> list[dict]:
    """As perguntas mais recentes, da mais nova para a mais antiga."""
    colunas = ("id", "criado_em", "origem", "pergunta", "titulo", "tipo", "bloqueada", "erro",
               "auditoria_aprovada", "tentativas", "segundos", "tokens_entrada", "tokens_saida", "custo_usd")
    linhas = conn.execute(
        f"SELECT {', '.join(colunas)} FROM consulta_registro ORDER BY criado_em DESC, id DESC LIMIT %s",
        (max(1, min(limite, 200)),)).fetchall()
    return [dict(zip(colunas, linha)) for linha in linhas]
