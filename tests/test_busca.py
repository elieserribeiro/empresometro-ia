"""Testes da busca nos documentos: palavras, significado, fusão e redução de repetições."""

import datetime as dt
import os
from pathlib import Path

import pytest

from empresometro.documentos import busca
from empresometro.documentos.busca import Filtros, Resultado

RAIZ = Path(__file__).resolve().parents[1]


def _resultado(trecho_id, texto="texto", companhia_id=1, documento_id=None, data=None) -> Resultado:
    return Resultado(
        trecho_id=trecho_id, texto=texto, companhia_id=companhia_id, companhia="ALFA", fonte="FRE",
        categoria=None, titulo="t", dt_referencia=data, pagina=1, link=None,
        documento_id=documento_id if documento_id is not None else trecho_id,
        chave_origem=f"doc{documento_id if documento_id is not None else trecho_id}",
    )


def test_termos_da_consulta_descarta_palavras_genericas():
    assert busca.termos_da_consulta("Quais são os principais riscos cambiais da companhia?") == [
        "são", "os", "riscos", "cambiais", "da",
    ]
    # Se só houver palavras genéricas, elas são mantidas para a busca não ficar vazia.
    assert busca.termos_da_consulta("companhia") == ["companhia"]


def test_fusao_soma_as_posicoes_das_duas_listas():
    textual = [_resultado(1), _resultado(2), _resultado(3)]
    vetorial = [_resultado(3), _resultado(4), _resultado(1)]
    fundidos = busca.fundir(textual, vetorial, pesos=(1.0, 1.0))
    # O trecho 1 (1º e 3º) e o 3 (3º e 1º) empatam e vêm antes dos que estão em uma lista só.
    assert [r.trecho_id for r in fundidos] == [1, 3, 2, 4]
    primeiro = fundidos[0]
    assert (primeiro.posicao_textual, primeiro.posicao_vetorial) == (1, 3)
    assert primeiro.pontuacao == pytest.approx(1 / 61 + 1 / 63)
    assert sorted(primeiro.origem) == ["textual", "vetorial"]
    assert fundidos[3].posicao_textual is None


def test_impressao_ignora_numeros_acentos_e_pontuacao():
    a = "4.3 - Descrição dos principais riscos de mercado.\nFormulário de Referência 2024"
    b = "4.3 – Descricao dos principais riscos de mercado  Formulário de Referência 2023"
    assert busca.impressao(a) == busca.impressao(b)
    assert busca.impressao(a) != busca.impressao("Outro assunto completamente diferente")
    # Fatos relevantes com o mesmo cabeçalho e assuntos diferentes não são repetições.
    cabecalho = "COSAN S.A. CNPJ 50.746.577/0001-15 NIRE 35.300.177.045 Companhia Aberta FATO RELEVANTE A COSAN S.A. " * 3
    assert busca.impressao(cabecalho + "aquisição da Gaspetro") != busca.impressao(cabecalho + "participação na Vale")


def test_anos_da_consulta_e_preferencia_pelo_ano_citado():
    assert busca.anos_da_consulta("parecer sobre as contas de 2024 e de 2023?") == {2023, 2024}
    assert busca.anos_da_consulta("riscos cambiais") == set()
    parecer = "O Conselho Fiscal opinou favoravelmente às demonstrações financeiras do exercício de "
    resultados = [_resultado(1, parecer + "2025", data=dt.date(2025, 12, 31)),
                  _resultado(2, parecer + "2024", data=dt.date(2024, 12, 31))]
    assert [r.trecho_id for r in busca.reduzir_repeticoes(resultados, limite=5)] == [1]
    resultados = [_resultado(1, parecer + "2025", data=dt.date(2025, 12, 31)),
                  _resultado(2, parecer + "2024", data=dt.date(2024, 12, 31))]
    assert [r.trecho_id for r in busca.reduzir_repeticoes(resultados, limite=5, anos={2024})] == [2]


def test_pesos_da_fusao():
    textual, vetorial = [_resultado(1), _resultado(2)], [_resultado(2), _resultado(1)]
    assert [r.trecho_id for r in busca.fundir(textual, vetorial, constante=10, pesos=(1.0, 2.0))] == [2, 1]


def test_reducao_de_repeticoes_fica_com_o_mais_recente():
    repetido = "A Companhia está exposta a riscos de mercado no curso normal de suas atividades em "
    resultados = [
        _resultado(1, repetido + "2022", data=dt.date(2022, 12, 31)),
        _resultado(2, "Texto único sobre câmbio", data=dt.date(2023, 12, 31)),
        _resultado(3, repetido + "2024", data=dt.date(2024, 12, 31)),
        _resultado(4, repetido + "2023", data=dt.date(2023, 12, 31)),
        _resultado(5, repetido + "2021", companhia_id=2, data=dt.date(2021, 12, 31)),
    ]
    for posicao, r in enumerate(resultados):
        r.pontuacao = 1.0 - posicao / 10
    reduzidos = busca.reduzir_repeticoes(resultados, limite=10)
    # O grupo repetido da companhia 1 vira um só (o de 2024), na posição do primeiro;
    # o mesmo texto em outra companhia é mantido.
    assert [r.trecho_id for r in reduzidos] == [3, 2, 5]
    assert reduzidos[0].semelhantes_omitidos == 2
    assert reduzidos[0].pontuacao == 1.0


def test_limite_de_trechos_por_documento():
    resultados = [_resultado(i, f"assunto diferente numero {'x' * i}", documento_id=7) for i in range(1, 6)]
    resultados.append(_resultado(9, "de outro documento", documento_id=8))
    reduzidos = busca.reduzir_repeticoes(resultados, limite=10, maximo_por_documento=2)
    assert [r.trecho_id for r in reduzidos] == [1, 2, 9]


def test_medidas_da_avaliacao(tmp_path):
    import json

    from empresometro.documentos import avaliacao

    resultados = [_resultado(1), _resultado(2), _resultado(3)]
    assert avaliacao.posicao_do_primeiro_relevante(resultados, {"doc2", "doc9"}) == 2
    assert avaliacao.posicao_do_primeiro_relevante(resultados, {"doc9"}) is None

    p1 = avaliacao.Pergunta("P01", "ALFA", 1, "evento", "?", "c", {"doc1"})
    p2 = avaliacao.Pergunta("P02", "ALFA", 1, "tema", "?", "c", {"doc1"})
    respostas = [
        avaliacao.Resposta(p1, "Por palavras", 1, 0.1), avaliacao.Resposta(p2, "Por palavras", 4, 0.3),
        avaliacao.Resposta(p1, "Híbrida", None, 1.0), avaliacao.Resposta(p2, "Híbrida", 2, 1.0),
    ]
    resumo = avaliacao.resumir(respostas)
    assert list(resumo) == ["Por palavras", "Híbrida"]
    assert resumo["Por palavras"]["recall@1"] == 0.5 and resumo["Por palavras"]["recall@5"] == 1.0
    assert resumo["Por palavras"]["mrr@10"] == pytest.approx((1 + 1 / 4) / 2)
    assert resumo["Híbrida"]["recall@3"] == 0.5 and resumo["Híbrida"]["por_tipo"]["evento"] == (0.0, 1)
    assert resumo["Por palavras"]["segundos"] == pytest.approx(0.2)
    nomes = [c.nome for c in avaliacao.grade_de_configuracoes()]
    assert len(nomes) == 6 and "Híbrida (20 candidatos, constante 60, significado ×2, título ×0.5)" in nomes

    destino = tmp_path / "relatorio.md"
    avaliacao.gerar_relatorio(respostas, 0.85, {"candidatos por lista": 60}, destino, tmp_path / "relatorio.csv")
    texto = destino.read_text(encoding="utf-8")
    assert "| **Por palavras** | 50% | 50% | 100% | 100% | 0,62 | 0,20 s |" in texto and "atinge a meta" in texto
    assert (tmp_path / "relatorio.csv").read_text(encoding="utf-8").count("\n") == 5

    # Revisão: texto dos primeiros resultados das perguntas erradas.
    respostas[2].primeiros = [_resultado(7, "Texto que talvez responda", data=dt.date(2024, 1, 2))]
    assert avaliacao.gerar_revisao(respostas, "Híbrida", tmp_path / "revisao.md") == 1
    revisao = (tmp_path / "revisao.md").read_text(encoding="utf-8")
    assert "## P01" in revisao and "Chave: `doc7`" in revisao and "> Texto que talvez responda" in revisao

    # Acréscimos ao gabarito valem como relevantes, e o resultado só com os originais também é medido.
    conjunto = tmp_path / "completo.json"
    conjunto.write_text(json.dumps({"perguntas": [
        {"id": "P01", "companhia": "A", "cd_cvm": 1, "tipo": "evento", "pergunta": "?", "criterio": "c",
         "relevantes": ["doc1"], "acrescimos": [{"chave": "doc7", "justificativa": "também responde"}]},
    ]}), encoding="utf-8")
    pergunta = avaliacao.carregar_conjunto(conjunto)[0]
    assert pergunta.relevantes == {"doc1", "doc7"} and pergunta.originais == {"doc1"}
    resposta = avaliacao.Resposta(pergunta, "Híbrida", 1, 0.1, posicao_original=None)
    resumo = avaliacao.resumir([resposta])
    assert resumo["Híbrida"]["recall@5"] == 1.0 and resumo["Híbrida"]["recall@5_original"] == 0.0
    avaliacao.gerar_relatorio([resposta], 0.85, {}, tmp_path / "r2.md")
    assert "acréscimos revisados em 1 perguntas" in (tmp_path / "r2.md").read_text(encoding="utf-8")

    conjunto = tmp_path / "conjunto.json"
    conjunto.write_text(json.dumps({"perguntas": [
        {"id": "P01", "companhia": "A", "cd_cvm": 1, "tipo": "evento", "pergunta": "?", "criterio": "c", "relevantes": []},
    ]}), encoding="utf-8")
    with pytest.raises(ValueError, match="sem documentos relevantes"):
        avaliacao.carregar_conjunto(conjunto)


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL não definida")
def test_busca_no_banco():
    from alembic import command
    from alembic.config import Config

    from empresometro.documentos import embeddings
    from empresometro.documentos.armazenamento import gravar_documento
    from empresometro.etl.fontes import conectar

    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "migrations"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    conn = conectar()
    conn.autocommit = True
    try:
        alfa, beta = (
            conn.execute(
                "INSERT INTO companhia (cnpj, cd_cvm, denominacao, ativa) VALUES (%s, %s, %s, true) RETURNING id", dados
            ).fetchone()[0]
            for dados in (("11111111000111", 1001, "ALFA ENERGIA S.A."), ("22222222000122", 2002, "BETA VAREJO S.A."))
        )
        risco = "A Companhia está exposta ao risco cambial porque parte da dívida é denominada em dólares. "
        gravar_documento(conn, companhia_id=alfa, fonte="FRE", chave="A:2023:risco", titulo="4. Fatores de risco",
                         paginas=[risco + "Formulário de Referência 2023"], dt_referencia="2023-12-31")
        gravar_documento(conn, companhia_id=alfa, fonte="FRE", chave="A:2024:risco", titulo="4. Fatores de risco",
                         paginas=[risco + "Formulário de Referência 2024"], dt_referencia="2024-12-31")
        gravar_documento(conn, companhia_id=alfa, fonte="IPE", chave="A:fato", titulo="Emissão de debêntures",
                         categoria="Fato Relevante", dt_referencia="2024-05-10",
                         paginas=["O Conselho aprovou a emissão de debêntures simples no valor de R$ 500 milhões."])
        gravar_documento(conn, companhia_id=beta, fonte="IPE", chave="B:fato", titulo="Pedido de recuperação",
                         categoria="Fato Relevante", dt_referencia="2024-08-01",
                         paginas=["A Companhia ajuizou pedido de recuperação judicial na comarca de São Paulo."])
        gravar_documento(conn, companhia_id=beta, fonte="IPE", chave="B:erro", titulo="Falhou", erro="HTTP 503")

        # Palavras: acha pelo radical, mesmo com a pergunta em linguagem natural.
        achados = busca.buscar(conn, "Quais são os riscos cambiais da companhia?")
        assert [r.companhia for r in achados] == ["ALFA ENERGIA S.A."]
        # Os dois formulários repetem o texto: fica o de 2024 e o de 2023 é contado como omitido.
        assert achados[0].dt_referencia == dt.date(2024, 12, 31)
        assert achados[0].semelhantes_omitidos == 1
        assert achados[0].posicao_textual == 1 and achados[0].posicao_vetorial is None

        # Pelo título: "ameaças" não está em nenhum texto, mas "fatores" está no título das seções de risco.
        assert busca.buscar_textual(conn, "principais fatores e ameaças") == []
        pelo_titulo = busca.buscar_por_titulo(conn, "principais fatores e ameaças")
        assert {r.titulo for r in pelo_titulo} == {"4. Fatores de risco"} and pelo_titulo[0].posicao_titulo == 1
        achados = busca.buscar(conn, "principais fatores e ameaças")
        assert achados[0].titulo == "4. Fatores de risco" and achados[0].origem == ["titulo"]
        assert busca.buscar(conn, "principais fatores e ameaças", com_titulo=False) == []

        # Quando nenhum trecho tem todas as palavras, vale ter ao menos uma.
        achados = busca.buscar(conn, "debêntures conversíveis em ações preferenciais")
        assert [r.titulo for r in achados] == ["Emissão de debêntures"]

        # Filtros por companhia, fonte, categoria e data.
        assert busca.buscar(conn, "recuperação judicial", filtros=Filtros(companhias=[alfa])) == []
        achados = busca.buscar(conn, "recuperação judicial", filtros=Filtros(companhias=[beta], fontes=["ipe"]))
        assert [r.titulo for r in achados] == ["Pedido de recuperação"]
        assert busca.buscar(conn, "risco cambial", filtros=Filtros(categorias=["Fato Relevante"])) == []
        achados = busca.buscar(conn, "risco cambial", filtros=Filtros(data_final=dt.date(2023, 12, 31)))
        assert [r.dt_referencia for r in achados] == [dt.date(2023, 12, 31)]
        assert busca.buscar(conn, "???") == []

        # Identificação de companhias por nome, código CVM e CNPJ.
        assert busca.identificar_companhias(conn, ["beta"]) == [(beta, "BETA VAREJO S.A.")]
        assert busca.identificar_companhias(conn, ["1001", "22222222000122"]) == [
            (alfa, "ALFA ENERGIA S.A."), (beta, "BETA VAREJO S.A."),
        ]
        assert busca.identificar_companhias(conn, ["inexistente"]) == []

        # Avaliação só por palavras: a pergunta sobre recuperação judicial acha o fato da BETA em 1º.
        from empresometro.documentos import avaliacao

        perguntas = [
            avaliacao.Pergunta("P01", "BETA", 2002, "evento", "pedido de recuperação judicial", "c", {"B:fato"}),
            avaliacao.Pergunta("P02", "ALFA", 1001, "tema", "exposição ao dólar", "c", {"A:fato"}),
        ]
        respostas = avaliacao.avaliar(conn, perguntas)
        assert [(r.pergunta.id, r.modo, r.posicao) for r in respostas] == [
            ("P01", "Por palavras", 1), ("P02", "Por palavras", None)]
        with pytest.raises(ValueError, match="não está no banco"):
            avaliacao.avaliar(conn, [avaliacao.Pergunta("P09", "X", 9999, "evento", "x", "c", {"x"})])

        # Catálogo dos documentos coletados: só os que têm texto, com o começo do primeiro trecho.
        import csv
        import tempfile

        from empresometro.documentos.__main__ import _exportar_catalogo

        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "catalogo.csv"
            assert _exportar_catalogo(conn, destino) == 0
            with open(destino, encoding="utf-8", newline="") as arquivo:
                catalogo = list(csv.DictReader(arquivo, delimiter=";"))
        assert [linha["chave_origem"] for linha in catalogo] == ["A:2023:risco", "A:2024:risco", "A:fato", "B:fato"]
        assert catalogo[2]["categoria"] == "Fato Relevante" and catalogo[2]["trechos"] == "1"
        assert catalogo[2]["inicio"].startswith("O Conselho aprovou a emissão de debêntures")

        # Com o pgvector real (no CI): busca por significado e híbrida.
        if conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0] != "0.0":
            trechos = dict(conn.execute(
                "SELECT d.chave_origem, t.id FROM trecho t JOIN documento_texto d ON d.id = t.documento_texto_id"
            ).fetchall())

            def eixo(posicao: int, segundo: int | None = None) -> str:
                valores = ["0"] * embeddings.DIMENSOES
                valores[posicao] = "1"
                if segundo is not None:
                    valores[posicao], valores[segundo] = "0.8", "0.6"
                return "[" + ",".join(valores) + "]"

            vetores = {"A:2023:risco": eixo(0), "A:2024:risco": eixo(0, 1), "A:fato": eixo(2), "B:fato": eixo(3)}
            for chave, vetor in vetores.items():
                conn.execute(
                    "INSERT INTO trecho_embedding (trecho_id, modelo, embedding) VALUES (%s, 'teste', %s::vector)",
                    (trechos[chave], vetor),
                )
            embeddings.criar_indice(conn)
            pergunta = [0.0] * embeddings.DIMENSOES
            pergunta[3] = 1.0  # mesmo sentido do fato relevante da BETA

            vizinhos = busca.buscar_vetorial(conn, pergunta, limite=2)
            assert vizinhos[0].titulo == "Pedido de recuperação" and vizinhos[0].posicao_vetorial == 1
            # Com filtro de companhia, a comparação é exata dentro do filtro.
            vizinhos = busca.buscar_vetorial(conn, pergunta, Filtros(companhias=[alfa]), limite=10)
            assert len(vizinhos) == 3 and {r.companhia for r in vizinhos} == {"ALFA ENERGIA S.A."}
            vizinhos = busca.buscar_vetorial(conn, pergunta, Filtros(fontes=["FRE"]), limite=10)
            assert {r.fonte for r in vizinhos} == {"FRE"}

            # Avaliação com um codificador simulado: o significado acha o fato da BETA pela pergunta da ALFA.
            respostas = avaliacao.avaliar(conn, [perguntas[0]], codificar=lambda texto: pergunta)
            assert {r.modo: r.posicao for r in respostas} == {
                "Por palavras": 1, "Por significado": 1, "Híbrida (20 candidatos, constante 60, significado ×2)": 1,
                "Híbrida (20 candidatos, constante 60, significado ×2, título ×1)": 1}
            # Pelo título, com vetor: os trechos das seções de risco, do mais próximo da pergunta para o menos.
            pelo_titulo = busca.buscar_por_titulo(conn, "fatores de risco", pergunta, Filtros(companhias=[alfa]))
            assert {r.titulo for r in pelo_titulo} == {"4. Fatores de risco"} and len(pelo_titulo) == 2
            respostas = avaliacao.avaliar(conn, [perguntas[0]], codificar=lambda texto: pergunta, filtrar_companhia=False,
                                          configuracoes=avaliacao.grade_de_configuracoes())
            assert len(respostas) == 6 and {r.modo: r.posicao for r in respostas}["Por significado"] == 1

            # Somente significado: as palavras da pergunta não entram.
            so_significado = busca.buscar(conn, "emissão de debêntures", vetor=pergunta, limite=1, por_palavras=False)
            assert so_significado[0].titulo == "Pedido de recuperação" and so_significado[0].posicao_textual is None

            # Híbrida: as palavras apontam para a ALFA e o significado para a BETA; os dois aparecem.
            hibridos = busca.buscar(conn, "emissão de debêntures", vetor=pergunta, limite=5)
            titulos = [r.titulo for r in hibridos]
            assert "Emissão de debêntures" in titulos and "Pedido de recuperação" in titulos
            debentures = next(r for r in hibridos if r.titulo == "Emissão de debêntures")
            assert debentures.posicao_textual == 1 and debentures.posicao_vetorial is not None
            assert sorted(debentures.origem) == ["textual", "titulo", "vetorial"]   # o título também contém as palavras
    finally:
        conn.close()
        command.downgrade(cfg, "base")
