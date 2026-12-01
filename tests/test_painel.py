"""Testes do painel: as peças (HTML e gráficos) e a tela inteira, com a API simulada."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from empresometro.painel import cliente, componentes  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "src" / "empresometro" / "painel" / "app.py")

RESPOSTA = {
    "pergunta": "Como está a Alfa?", "titulo": "Raio-X: ALFA ENERGIA S.A.", "tipo": "ambas",
    "companhia": {"cd_cvm": 1000, "denominacao": "ALFA ENERGIA S.A.", "setor": "Energia Elétrica",
                  "situacao_emissor": "Em Recuperação Judicial", "ativa": True},
    "periodo": "Exercícios de 2021 a 2025 e 12 meses até 30/09/2026",
    "indicadores": [
        {"codigo": "RECEITA_LIQUIDA", "nome": "Receita líquida", "unidade": "R$", "periodo": "12M", "data": "2026-09-30",
         "valor": 4.2e9, "texto": "R$ 4,20 bilhões"},
        {"codigo": "ROE", "nome": "ROE", "unidade": "%", "periodo": "ANUAL", "data": "2025-12-31", "valor": 14.1,
         "texto": "14,1%", "mediana_setor": 12.0, "texto_mediana": "12,0%"}],
    "graficos": [{"tipo": "barras", "titulo": "ROE", "unidade": "%",
                  "pontos": [{"rotulo": "2024", "valor": 12.0}, {"rotulo": "2025", "valor": 14.1}]}],
    "tabelas": [{"titulo": "Histórico anual", "colunas": ["Indicador", "2024", "2025"], "linhas": [["ROE", "12,0%", "14,1%"]]}],
    "analise": "O ROE foi de 14,1% [F1].\n\nHouve pedido de recuperação judicial [D1].",
    "alertas": ["A companhia está em recuperação judicial."],
    "fontes": [{"id": "F1", "tipo": "indicadores", "descricao": "Indicadores calculados", "data": "2026-09-30",
                "link": "https://dados.cvm.gov.br/x"},
               {"id": "D1", "tipo": "documento", "descricao": "Fato relevante", "data": "2025-03-10", "pagina": 2,
                "link": "javascript:alert(1)", "trecho": "A Companhia   ajuizou pedido."}],
    "sugestoes": ["Compare a Alfa com a Eletro 1"],
    "auditoria": {"aprovada": True, "tentativas": 1},
    "uso": {"chamadas": 2, "modelo": "simulado", "segundos": 1.5},
}


def test_pecas_do_painel():
    # Período de cada número: 12 meses ou exercício.
    cartoes = componentes.indicadores(RESPOSTA["indicadores"])
    assert "R$ 4,20 bi<" in cartoes and "12 meses até 30/09/2026" in cartoes
    assert "Exercício de 2025" in cartoes and "Mediana do setor: 12,0%" in cartoes

    # Situação fora do normal vira selo de alerta; "Fase Operacional" não aparece.
    assert 'emp-selo alerta">Em Recuperação Judicial' in componentes.contexto(RESPOSTA)
    normal = {**RESPOSTA, "companhia": {**RESPOSTA["companhia"], "situacao_emissor": "Fase Operacional"}}
    assert "alerta" not in componentes.contexto(normal)

    # Texto do modelo e dos documentos nunca entra como HTML.
    perigosa = componentes.analise("Lucro <script>alert(1)</script> [F1]\n\nOutro <b>parágrafo</b>.", ["<img src=x>"])
    assert "<script>" not in perigosa and "&lt;script&gt;" in perigosa and "<img" not in perigosa
    assert perigosa.count("<p>") == 2 and '<span class="emp-cit">F1</span>' in perigosa
    assert "<h1>" not in componentes.contexto({"titulo": "<h1>x</h1>", "pergunta": "<i>y</i>"})
    assert "<td>&lt;b&gt;" in componentes.tabela({"titulo": "t", "colunas": ["a"], "linhas": [["<b>"]]})

    # Fontes: data e página legíveis; só links http(s) viram link.
    fontes = componentes.fontes(RESPOSTA["fontes"])
    assert "(30/09/2026)" in fontes and "(10/03/2025, página 2)" in fontes
    assert 'href="https://dados.cvm.gov.br/x"' in fontes and "javascript:" not in fontes
    assert "“A Companhia ajuizou pedido.”" in fontes

    # Conferência automática e pergunta recusada.
    assert "aprovados" in componentes.conferencia(RESPOSTA)
    assert "recusada" in componentes.conferencia({"bloqueada": True, "uso": {"chamadas": 0}})
    reprovada = {**RESPOSTA, "auditoria": {"aprovada": False, "tentativas": 2}}
    assert "não confirmados" in componentes.conferencia(reprovada)


def test_graficos():
    # Reais em bilhões, percentuais, taxas ao ano e câmbio, sempre com vírgula decimal.
    assert componentes.escala([4.2e9, 1e9], "R$") == (1e9, "R$ ", " bi", 1)
    assert componentes.escala([4.2e6], "R$") == (1e6, "R$ ", " mi", 1)
    assert componentes.escala([13.75], "% a.a.") == (1, "", "%", 2)
    assert componentes.escala([5.4], "R$/US$") == (1, "R$ ", "", 2)

    barras = componentes.figura(RESPOSTA["graficos"][0])
    assert barras.data[0].type == "bar" and list(barras.data[0].text) == ["12,0%", "14,1%"]
    assert barras.layout.xaxis.type == "category"       # anos não viram números contínuos

    prejuizo = componentes.figura({"tipo": "barras", "titulo": "Lucro", "unidade": "R$", "pontos": [
        {"rotulo": "2024", "valor": -8.2e9}, {"rotulo": "2025", "valor": 4.9e9}]})
    assert list(prejuizo.data[0].text) == ["-R$ 8,2 bi", "R$ 4,9 bi"]

    linha = componentes.figura({"tipo": "linha", "titulo": "Selic", "unidade": "% a.a.",
                                "pontos": [{"rotulo": "2024", "valor": 12.25}, {"rotulo": "2025", "valor": None}]})
    assert linha.data[0].type == "scatter" and list(linha.data[0].text) == ["12,25%"]

    # Nomes longos (ranking): barras deitadas, com a primeira colocada em cima.
    ranking = componentes.figura({"tipo": "barras", "titulo": "ROE", "unidade": "%", "pontos": [
        {"rotulo": "CIA PIRATININGA DE FORÇA E LUZ", "valor": 85.0}, {"rotulo": "ELEKTRO REDES S.A.", "valor": 47.3}]})
    assert ranking.data[0].orientation == "h" and ranking.data[0].y[-1] == "CIA PIRATININGA DE FORÇA E LUZ"


def test_tela_completa(monkeypatch):
    from streamlit.testing.v1 import AppTest

    perguntas = []

    def api_simulada(pergunta, url=None):
        perguntas.append(pergunta)
        if "erro" in pergunta:
            raise cliente.ApiIndisponivel("Não foi possível falar com a API.")
        return {**RESPOSTA, "pergunta": pergunta, "tipo": "documental" if "documental" in pergunta else "ambas"}

    monkeypatch.setattr(cliente, "perguntar", api_simulada)
    tela = AppTest.from_file(APP, default_timeout=30).run()
    assert not tela.exception
    assert any("Experimente uma destas perguntas" in m.value for m in tela.markdown)
    assert len(tela.button) == 5                         # quatro exemplos e o botão de perguntar

    # Pergunta digitada: os sete espaços aparecem.
    tela.text_input[0].set_value("  Como está   a Alfa? ")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    assert not tela.exception and perguntas == ["Como está a Alfa?"], tela.exception
    pagina = " ".join(m.value for m in tela.markdown)
    for espaco in ("1 · Pergunta e contexto", "2 · Indicadores-chave", "3 · Gráficos", "4 · Tabela analítica",
                   "5 · Análise e pontos de atenção", "6 · Evidências e fontes", "7 · Aprofundar"):
        assert espaco in pagina, espaco
    assert "Raio-X: ALFA ENERGIA S.A." in pagina and len(tela.get("plotly_chart")) == 1

    # Pergunta sobre documentos: a análise e as fontes vêm antes dos números.
    tela.text_input[0].set_value("documental")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    pagina = " ".join(m.value for m in tela.markdown)
    assert "2 · Análise e pontos de atenção" in pagina and "3 · Evidências e fontes" in pagina
    assert "4 · Indicadores-chave" in pagina and "7 · Aprofundar" in pagina
    tela.text_input[0].set_value("Como está a Alfa?")
    next(b for b in tela.button if b.label == "Perguntar").click().run()

    # Sugestão de aprofundamento vira a próxima pergunta.
    sugestao = next(b for b in tela.button if b.label == "Compare a Alfa com a Eletro 1")
    sugestao.click().run()
    assert perguntas[-1] == "Compare a Alfa com a Eletro 1"

    # API fora do ar: mensagem de erro, e o painel anterior continua na tela.
    tela.text_input[0].set_value("pergunta com erro")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    assert not tela.exception and "Não foi possível falar com a API." in tela.error[0].value
    assert any("Raio-X: ALFA ENERGIA S.A." in m.value for m in tela.markdown)


def test_cliente_da_api(monkeypatch):
    import httpx

    def resposta(codigo, corpo):
        return lambda *a, **k: httpx.Response(codigo, json=corpo, request=httpx.Request("POST", "http://api"))

    monkeypatch.setattr(httpx, "post", resposta(200, {"titulo": "ok"}))
    assert cliente.perguntar("abc") == {"titulo": "ok"}
    monkeypatch.setattr(httpx, "post", resposta(503, {"detail": "Modelo de linguagem indisponível."}))
    with pytest.raises(cliente.ApiIndisponivel, match="Modelo de linguagem indisponível"):
        cliente.perguntar("abc")
    monkeypatch.setattr(httpx, "post", resposta(422, {"detail": []}))
    with pytest.raises(cliente.ApiIndisponivel, match="entre 3 e 500"):
        cliente.perguntar("a")

    def sem_conexao(*a, **k):
        raise httpx.ConnectError("recusada")

    monkeypatch.setattr(httpx, "post", sem_conexao)
    with pytest.raises(cliente.ApiIndisponivel, match="iniciando"):
        cliente.perguntar("abc")
    monkeypatch.setattr(httpx, "get", sem_conexao)
    assert cliente.situacao() is None
