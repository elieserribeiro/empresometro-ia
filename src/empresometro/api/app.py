"""API REST do Empresômetro IA (FastAPI).

    uvicorn empresometro.api.app:app --host 0.0.0.0 --port 8000

Rotas:
- GET  /health                          situação do serviço e do banco
- GET  /v1/companies?busca=nome         companhias cujo nome combina com a busca
- GET  /v1/companies/{cd_cvm}/indicators  indicadores-chave de uma companhia
- POST /v1/query                        pergunta em linguagem natural
"""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager

from fastapi import FastAPI, HTTPException, Query

from ..agentes import ferramentas
from ..agentes.contratos import Pergunta, Resposta
from ..agentes.grafo import responder
from ..agentes.modelo import ModeloIndisponivel, ModeloLangChain
from ..etl.fontes import conectar


@contextmanager
def conexao():
    conn = conectar()
    conn.autocommit = True
    try:
        yield conn
    finally:
        conn.close()


def criar_app(modelo=None, codificar=None, carregar_codificador: bool = True) -> FastAPI:
    """Cria a aplicação. Nos testes, `modelo` e `codificar` são substituídos por versões simuladas."""
    recursos = {"modelo": modelo, "codificar": codificar}

    @asynccontextmanager
    async def ciclo(app: FastAPI):
        # O modelo de embeddings é carregado uma vez, na subida, e reaproveitado em todas as perguntas.
        if recursos["codificar"] is None and carregar_codificador:
            from ..agentes.__main__ import carregar_codificador as carregar

            recursos["codificar"] = carregar()
        yield

    app = FastAPI(title="Empresômetro IA", version="0.1.0", lifespan=ciclo,
                  description="Inteligência empresarial sobre dados públicos da CVM, do Banco Central e do IBGE.")

    @app.get("/health")
    def saude() -> dict:
        try:
            with conexao() as conn:
                companhias = conn.execute("SELECT count(*) FROM companhia").fetchone()[0]
            return {"situacao": "ok", "companhias": companhias, "busca_por_significado": recursos["codificar"] is not None}
        except Exception as erro:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=f"Banco de dados indisponível: {type(erro).__name__}") from erro

    @app.get("/v1/companies")
    def companhias(busca: str = Query(..., min_length=2, max_length=80)) -> list[dict]:
        with conexao() as conn:
            return ferramentas.identificar_companhia(conn, busca)[:20]

    @app.get("/v1/companies/{cd_cvm}/indicators")
    def indicadores(cd_cvm: int) -> dict:
        with conexao() as conn:
            linha = conn.execute(
                "SELECT c.id, c.cd_cvm, c.denominacao, c.ativa, c.situacao_emissor, s.nome_cvm, s.setor_base "
                "FROM companhia c LEFT JOIN setor s ON s.id = c.setor_id WHERE c.cd_cvm = %s "
                "ORDER BY c.ativa DESC LIMIT 1", (cd_cvm,)).fetchone()
            if linha is None:
                raise HTTPException(status_code=404, detail="Companhia não encontrada.")
            companhia = dict(zip(("id", "cd_cvm", "denominacao", "ativa", "situacao_emissor", "setor", "setor_base"), linha))
            dados = ferramentas.raio_x(conn, companhia)
        return {"companhia": {k: v for k, v in companhia.items() if k != "id"}, **dados}

    @app.post("/v1/query", response_model=Resposta)
    def consultar(entrada: Pergunta) -> Resposta:
        if recursos["modelo"] is None:
            try:
                recursos["modelo"] = ModeloLangChain()
            except ModeloIndisponivel as erro:
                raise HTTPException(status_code=503, detail=str(erro)) from erro
        with conexao() as conn:
            return responder(conn, recursos["modelo"], entrada.pergunta, recursos["codificar"])

    return app


app = criar_app()
