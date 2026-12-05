"""API REST do Empresômetro IA (FastAPI).

    uvicorn empresometro.api.app:app --host 0.0.0.0 --port 8000

Rotas:
- GET  /health                          situação do serviço e do banco
- GET  /v1/companies?busca=nome         companhias cujo nome combina com a busca
- GET  /v1/companies/{cd_cvm}/indicators  indicadores-chave de uma companhia
- POST /v1/compare                      indicadores de duas a quatro companhias lado a lado
- GET  /v1/rankings?setor=&indicador=   companhias de um setor ordenadas por um indicador
- GET  /v1/glossary                     conceitos explicados em linguagem simples
- POST /v1/documents/search             trechos de documentos mais próximos de uma consulta
- POST /v1/query                        pergunta em linguagem natural
- GET  /v1/admin/...                    área administrativa, protegida por senha (ver administracao.py)
"""

from __future__ import annotations

import datetime as dt
import logging
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from ..agentes import ferramentas, glossario, protecao, rastreio, registro
from ..agentes.contratos import Pergunta, Resposta
from ..agentes.grafo import SUGESTOES_INICIAIS, responder
from ..agentes.modelo import ModeloIndisponivel, ModeloLangChain
from ..documentos import busca
from ..etl.fontes import conectar
from . import administracao


registrador = logging.getLogger(__name__)


def aquecer(codificar) -> None:
    """Paga, na subida, os custos da primeira pergunta sobre documentos.

    Medido no Langfuse em 02/12/2026: na primeira pergunta depois de subir, codificar a pergunta levou
    5 s (contra 0,2 s nas seguintes) e a busca por significado, 6 s (contra 0,2 a 0,5 s), porque os
    vetores ainda não estavam na memória. Aqui a codificação é feita uma vez, antes de a API ficar
    pronta, e a leitura dos vetores roda em segundo plano. Uma falha no aquecimento não impede a subida.
    """
    if codificar is None:
        return
    try:
        codificar("aquecimento do modelo de busca")
    except Exception:  # noqa: BLE001
        registrador.exception("Não foi possível aquecer o modelo de embeddings.")

    def ler_vetores() -> None:
        try:
            inicio = time.monotonic()
            with conexao() as conn:
                # Calcular a norma obriga o banco a ler cada vetor do disco, o que os deixa na memória.
                lidos = conn.execute("SELECT count(*) FROM trecho_embedding WHERE vector_norm(embedding) >= 0").fetchone()[0]
            print(f"Vetores aquecidos: {lidos} em {time.monotonic() - inicio:.1f} s.", flush=True)
        except Exception:  # noqa: BLE001
            registrador.exception("Não foi possível aquecer os vetores dos documentos.")

    threading.Thread(target=ler_vetores, name="aquecimento", daemon=True).start()


@contextmanager
def conexao():
    conn = conectar()
    conn.autocommit = True
    try:
        yield conn
    finally:
        conn.close()


class Comparacao(BaseModel):
    companhias: list[int] = Field(..., min_length=2, max_length=4, description="Códigos CVM das companhias.")
    indicadores: list[str] = Field(default_factory=list, description="Códigos dos indicadores; vazio usa os do raio-X.")


class BuscaDocumental(BaseModel):
    consulta: str = Field(..., min_length=3, max_length=300, description="Palavras ou frase a procurar.")
    companhias: list[int] = Field(default_factory=list, max_length=10,
                                  description="Códigos CVM; vazio procura em todas as companhias com documentos.")
    fontes: list[Literal["IPE", "FRE", "PARECER"]] = Field(
        default_factory=list, description="IPE: fatos relevantes e comunicados; FRE: Formulário de Referência; "
                                          "PARECER: pareceres e declarações. Vazio procura em todas.")
    data_inicial: dt.date | None = None
    data_final: dt.date | None = None
    limite: int = Field(8, ge=1, le=20)


class TrechoEncontrado(BaseModel):
    posicao: int
    companhia: str
    fonte: str
    categoria: str | None
    titulo: str
    data: dt.date | None
    pagina: int | None
    link: str | None
    trecho: str
    encontrado_por: list[str]            # 'textual', 'vetorial', 'titulo'
    semelhantes_omitidos: int


class ResultadoDaBusca(BaseModel):
    consulta: str
    modo: Literal["hibrida", "textual"]  # 'textual' quando o modelo de embeddings não está carregado
    resultados: list[TrechoEncontrado]


def _companhia_por_codigo(conn, cd_cvm: int) -> dict:
    linha = conn.execute(
        "SELECT c.id, c.cd_cvm, c.denominacao, c.ativa, c.situacao_emissor, s.nome_cvm, s.setor_base "
        "FROM companhia c LEFT JOIN setor s ON s.id = c.setor_id WHERE c.cd_cvm = %s "
        "ORDER BY c.ativa DESC LIMIT 1", (cd_cvm,)).fetchone()
    if linha is None:
        raise HTTPException(status_code=404, detail=f"Companhia não encontrada: {cd_cvm}.")
    return dict(zip(("id", "cd_cvm", "denominacao", "ativa", "situacao_emissor", "setor", "setor_base"), linha))


def criar_app(modelo=None, codificar=None, carregar_codificador: bool = True) -> FastAPI:
    """Cria a aplicação. Nos testes, `modelo` e `codificar` são substituídos por versões simuladas."""
    recursos = {"modelo": modelo, "codificar": codificar}

    @asynccontextmanager
    async def ciclo(app: FastAPI):
        # O modelo de embeddings é carregado uma vez, na subida, e reaproveitado em todas as perguntas.
        if recursos["codificar"] is None and carregar_codificador:
            from ..agentes.__main__ import carregar_codificador as carregar

            recursos["codificar"] = carregar()
            aquecer(recursos["codificar"])
        yield

    app = FastAPI(title="Empresômetro IA", version="0.1.0", lifespan=ciclo,
                  description="Inteligência empresarial sobre dados públicos da CVM, do Banco Central e do IBGE.")

    @app.get("/health")
    def saude() -> dict:
        try:
            with conexao() as conn:
                companhias = conn.execute("SELECT count(*) FROM companhia").fetchone()[0]
            return {"situacao": "ok", "companhias": companhias, "busca_por_significado": recursos["codificar"] is not None,
                    # Verdadeiro quando as perguntas também são enviadas ao Langfuse (serviço externo).
                    "rastreamento_externo": rastreio.ativo(),
                    # Verdadeiro quando há senha definida para a área administrativa.
                    "administracao": administracao.senha_configurada() is not None}
        except Exception as erro:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=f"Banco de dados indisponível: {type(erro).__name__}") from erro

    @app.get("/v1/companies")
    def companhias(busca: str = Query(..., min_length=2, max_length=80)) -> list[dict]:
        with conexao() as conn:
            return ferramentas.identificar_companhia(conn, busca)[:20]

    @app.get("/v1/companies/{cd_cvm}/indicators")
    def indicadores(cd_cvm: int) -> dict:
        with conexao() as conn:
            companhia = _companhia_por_codigo(conn, cd_cvm)
            dados = ferramentas.raio_x(conn, companhia)
        return {"companhia": {k: v for k, v in companhia.items() if k != "id"}, **dados}

    @app.post("/v1/compare")
    def comparar(entrada: Comparacao) -> dict:
        with conexao() as conn:
            companhias = [_companhia_por_codigo(conn, codigo) for codigo in dict.fromkeys(entrada.companhias)]
            if len(companhias) < 2:
                raise HTTPException(status_code=422, detail="Informe ao menos duas companhias diferentes.")
            return ferramentas.comparar(conn, companhias, entrada.indicadores)

    @app.get("/v1/rankings")
    def rankings(setor: str = Query(..., min_length=3, max_length=80), indicador: str = "ROE",
                 ordem: str = Query("maior", pattern="^(maior|menor)$"), limite: int = Query(10, ge=1, le=50)) -> dict:
        with conexao() as conn:
            setores = ferramentas.identificar_setor(conn, setor)
            if not setores:
                raise HTTPException(status_code=404, detail="Setor não encontrado.")
            return {"setor": setores[0], **ferramentas.ranking(conn, setores[0], indicador.upper(), ordem, limite)}

    @app.get("/v1/glossary")
    def conceitos() -> list[dict]:
        return glossario.conceitos()

    @app.post("/v1/documents/search", response_model=ResultadoDaBusca)
    def buscar_documentos(entrada: BuscaDocumental) -> ResultadoDaBusca:
        if entrada.data_inicial and entrada.data_final and entrada.data_inicial > entrada.data_final:
            raise HTTPException(status_code=422, detail="A data inicial é posterior à data final.")
        codificar = recursos["codificar"]
        with conexao() as conn:
            ids = [_companhia_por_codigo(conn, codigo)["id"] for codigo in dict.fromkeys(entrada.companhias)]
            filtros = busca.Filtros(companhias=ids or None, fontes=list(entrada.fontes) or None,
                                    data_inicial=entrada.data_inicial, data_final=entrada.data_final)
            vetor = codificar(entrada.consulta) if codificar is not None else None
            achados = busca.buscar(conn, entrada.consulta, vetor=vetor, filtros=filtros, limite=entrada.limite)
        return ResultadoDaBusca(
            consulta=entrada.consulta, modo="hibrida" if vetor is not None else "textual",
            resultados=[TrechoEncontrado(
                posicao=n, companhia=r.companhia, fonte=r.fonte, categoria=r.categoria, titulo=r.titulo,
                data=r.dt_referencia, pagina=r.pagina, link=r.link, trecho=" ".join(r.texto.split())[:1200],
                encontrado_por=r.origem, semelhantes_omitidos=r.semelhantes_omitidos,
            ) for n, r in enumerate(achados, start=1)])

    @app.post("/v1/query", response_model=Resposta)
    def consultar(entrada: Pergunta) -> Resposta:
        def registrar(conn, resposta, erro=None):
            registro.gravar(conn, resposta, origem="api", pergunta=entrada.pergunta,
                            anteriores=len(entrada.anteriores), erro=erro)

        if protecao.verificar_pergunta(entrada.pergunta):
            # Recusada antes de qualquer chamada ao modelo (nem exige a chave configurada).
            recusa = Resposta(pergunta=entrada.pergunta, titulo="Pergunta não atendida", bloqueada=True,
                              analise=protecao.MENSAGEM_DE_RECUSA, sugestoes=SUGESTOES_INICIAIS,
                              uso={"chamadas": 0, "tokens_entrada": 0, "tokens_saida": 0})
            try:
                with conexao() as conn:
                    registrar(conn, recusa)
            except Exception:  # noqa: BLE001 - a recusa não depende do banco
                pass
            return recusa
        with conexao() as conn:
            if recursos["modelo"] is None:
                try:
                    recursos["modelo"] = ModeloLangChain()
                except ModeloIndisponivel as erro:
                    registrar(conn, None, erro=str(erro)[:500])
                    raise HTTPException(status_code=503, detail=str(erro)) from erro
            try:
                resposta = responder(conn, recursos["modelo"], entrada.pergunta, recursos["codificar"],
                                     anteriores=entrada.anteriores, origem="api", sessao=entrada.sessao)
            except Exception as erro:  # noqa: BLE001 - registra a falha e deixa o erro seguir
                registrar(conn, None, erro=f"{type(erro).__name__}: {erro}"[:500])
                raise
            registrar(conn, resposta)
            return resposta

    app.include_router(administracao.criar_rotas(conexao))
    return app


app = criar_app()
