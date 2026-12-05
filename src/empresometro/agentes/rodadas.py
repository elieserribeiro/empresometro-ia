"""Rodadas de avaliação: guarda o resumo de cada execução, para a área administrativa.

Três tipos: "respostas" (avaliação das respostas, com as conferências próprias e o RAGAS), "ataques"
(teste das barreiras de proteção) e "busca" (avaliação da recuperação dos documentos). O relatório
completo continua em `docs/avaliacao`; a gravação aqui é acessória e nunca interrompe a avaliação.
"""

from __future__ import annotations

import json
import logging

import psycopg

registrador = logging.getLogger(__name__)
TIPOS = ("respostas", "ataques", "busca")


def gravar(conn: psycopg.Connection, tipo: str, casos: int, resumo: dict, modelo: str | None = None,
           juiz: str | None = None) -> int | None:
    """Grava o resumo de uma rodada e devolve o número dela; None se a gravação falhou."""
    if tipo not in TIPOS:
        raise ValueError(f"Tipo de rodada desconhecido: {tipo}")
    try:
        with conn.transaction():
            return conn.execute(
                "INSERT INTO avaliacao_rodada (tipo, modelo, juiz, casos, resumo) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (tipo, (modelo or None) and modelo[:80], (juiz or None) and juiz[:80], casos,
                 json.dumps(resumo, ensure_ascii=False, default=str))).fetchone()[0]
    except Exception:  # noqa: BLE001 - a gravação é acessória
        registrador.exception("Não foi possível gravar a rodada de avaliação.")
        return None


def gravar_em_nova_conexao(tipo: str, casos: int, resumo: dict, modelo: str | None = None,
                           juiz: str | None = None) -> int | None:
    """O mesmo que `gravar`, abrindo a própria conexão (a da avaliação já foi fechada)."""
    from ..etl.fontes import conectar

    try:
        conn = conectar()
    except Exception:  # noqa: BLE001
        registrador.exception("Não foi possível conectar para gravar a rodada de avaliação.")
        return None
    try:
        conn.autocommit = True
        return gravar(conn, tipo, casos, resumo, modelo, juiz)
    finally:
        conn.close()


def historico(conn: psycopg.Connection, limite: int = 10) -> dict[str, list[dict]]:
    """As rodadas mais recentes de cada tipo, da mais nova para a mais antiga."""
    colunas = ("id", "criado_em", "tipo", "modelo", "juiz", "casos", "resumo")
    linhas = conn.execute(
        f"""
        SELECT {', '.join(colunas)} FROM (
            SELECT *, row_number() OVER (PARTITION BY tipo ORDER BY criado_em DESC, id DESC) AS ordem
            FROM avaliacao_rodada) r
        WHERE ordem <= %s ORDER BY tipo, criado_em DESC, id DESC
        """, (max(1, min(limite, 50)),)).fetchall()
    resultado: dict[str, list[dict]] = {tipo: [] for tipo in TIPOS}
    for linha in linhas:
        rodada = dict(zip(colunas, linha))
        resultado.setdefault(rodada["tipo"], []).append(rodada)
    return resultado
