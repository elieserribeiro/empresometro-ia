"""Testes do painel: as peças (HTML e gráficos) e a tela inteira, com a API simulada."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from empresometro.painel import cliente, componentes  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "src" / "empresometro" / "painel" / "app.py")

CONCEITOS = [
    {"termo": "Receita líquida", "grupo": "Valores de base", "explicacao": "Tudo o que a companhia vendeu.",
     "calculo": "DRE 3.01", "observacao": None, "codigo": "RECEITA_LIQUIDA"},
    {"termo": "ROE (retorno sobre o patrimônio)", "grupo": "Rentabilidade", "explicacao": "Lucro sobre o patrimônio.",
     "calculo": "Lucro líquido / patrimônio médio", "observacao": "Não calculado com patrimônio negativo.", "codigo": "ROE"},
    {"termo": "ROA (retorno sobre o ativo)", "grupo": "Rentabilidade", "explicacao": "Lucro sobre o ativo.",
     "calculo": "Lucro líquido / ativo médio", "observacao": None, "codigo": "ROA"},
    {"termo": "Mediana do setor", "grupo": "Termos gerais", "explicacao": "O valor do meio.", "calculo": None,
     "observacao": None, "codigo": None},
]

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
    "sugestoes": ["Compare a Alfa com a Eletro 1", "Quais os riscos da Alfa?", "O que disseram os auditores da Alfa?",
                  "Como a Selic afetou a Alfa?", "Como evoluiu a dívida da Alfa?"],
    "auditoria": {"aprovada": True, "tentativas": 1},
    "uso": {"chamadas": 2, "modelo": "simulado", "segundos": 1.5},
}


def test_pecas_do_painel():
    # Período de cada número: 12 meses ou exercício.
    cartoes = componentes.indicadores(RESPOSTA["indicadores"])
    assert "R$ 4,20 bi<" in cartoes and "12 meses até 30/09/2026" in cartoes
    assert "Exercício de 2025" in cartoes and "Mediana do setor: 12,0%" in cartoes

    # Negativos em vermelho nos cartões e nas tabelas; texto comum com hífen não é número negativo.
    prejuizo = componentes.indicadores([{**RESPOSTA["indicadores"][1], "valor": -22.3, "texto": "-22,3%"}])
    assert 'class="valor neg">-22,3%' in prejuizo and 'class="valor neg"' not in cartoes
    linhas = componentes.tabela({"titulo": "t", "colunas": ["Indicador", "2024", "2025"], "linhas": [
        ["Lucro líquido", "-R$ 8,20 bilhões", "R$ 4,90 bilhões"], ["Margem", "-17,7%", "- sem dado"]]})
    assert linhas.count('class="neg"') == 2 and '<td class="neg">-R$ 8,20 bilhões</td>' in linhas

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


def test_conceitos_e_sugestoes():
    # Conceitos citados na resposta (indicadores, gráficos, tabelas) ficam separados dos demais.
    presentes, demais = componentes.conceitos_da_resposta(CONCEITOS, RESPOSTA)
    assert [c["codigo"] for c in presentes] == ["RECEITA_LIQUIDA", "ROE", None]      # None: mediana do setor
    assert [c["codigo"] for c in demais] == ["ROA"]
    cartao = componentes.conceito({**CONCEITOS[1], "explicacao": "<b>x</b>"})
    assert "&lt;b&gt;" in cartao and "Como é calculado: Lucro líquido / patrimônio médio" in cartao
    assert "Atenção: Não calculado" in cartao

    # Sugestões: saem as já perguntadas (sem diferenciar maiúsculas e espaços) e as repetidas.
    lista = ["A?", "B?", "B?", "C?", "D?", "E?"]
    assert componentes.sugestoes_novas(lista, []) == ["A?", "B?", "C?"]
    assert componentes.sugestoes_novas(lista, ["  a? ", "C?"]) == ["B?", "D?", "E?"]
    assert componentes.sugestoes_novas(lista, lista) == []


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
    # Negativos em vermelho, na barra e no número; os demais continuam em azul.
    assert list(prejuizo.data[0].marker.color) == [componentes.VERMELHO, componentes.AZUL]
    assert list(prejuizo.data[0].textfont.color) == [componentes.VERMELHO, componentes.TINTA]

    linha = componentes.figura({"tipo": "linha", "titulo": "Selic", "unidade": "% a.a.",
                                "pontos": [{"rotulo": "2024", "valor": 12.25}, {"rotulo": "2025", "valor": None}]})
    assert linha.data[0].type == "scatter" and list(linha.data[0].text) == ["12,25%"]

    # Nomes longos (ranking): barras deitadas, com a primeira colocada em cima.
    ranking = componentes.figura({"tipo": "barras", "titulo": "ROE", "unidade": "%", "pontos": [
        {"rotulo": "CIA PIRATININGA DE FORÇA E LUZ", "valor": 85.0}, {"rotulo": "ELEKTRO REDES S.A.", "valor": 47.3}]})
    assert ranking.data[0].orientation == "h" and ranking.data[0].y[-1] == "CIA PIRATININGA DE FORÇA E LUZ"
    # Com valores negativos, o eixo ganha folga à esquerda para o número não cair sobre o nome.
    misto = componentes.figura({"tipo": "barras", "titulo": "ROE", "unidade": "%", "pontos": [
        {"rotulo": "ALUBAR METAIS E CABOS S.A.", "valor": 35.1}, {"rotulo": "TUPY SA", "valor": -21.8}]})
    assert misto.layout.xaxis.range[0] < -21.8 - 5 and misto.layout.xaxis.range[1] > 35.1 + 5
    assert ranking.layout.xaxis.range[0] == 0


def test_tela_completa(monkeypatch):
    from streamlit.testing.v1 import AppTest

    perguntas, contextos = [], []

    sessoes = []

    def api_simulada(pergunta, anteriores=None, url=None, sessao=None):
        perguntas.append(pergunta)
        sessoes.append(sessao)
        contextos.append(anteriores or [])
        if "ignore" in pergunta:
            return {"pergunta": pergunta, "titulo": "Pergunta não atendida", "analise": "Recusada.", "bloqueada": True}
        if "erro" in pergunta:
            raise cliente.ApiIndisponivel("Não foi possível falar com a API.")
        return {**RESPOSTA, "pergunta": pergunta, "tipo": "documental" if "documental" in pergunta else "ambas"}

    monkeypatch.setattr(cliente, "perguntar", api_simulada)
    monkeypatch.setattr(cliente, "conceitos", lambda url=None: CONCEITOS)
    monkeypatch.setattr(cliente, "situacao", lambda url=None: {"situacao": "ok", "rastreamento_externo": True})
    tela = AppTest.from_file(APP, default_timeout=30).run()
    assert not tela.exception
    assert any("Experimente uma destas perguntas" in m.value for m in tela.markdown)
    # Com o rastreamento ligado na API, o aviso diz que as perguntas vão também a um serviço externo.
    assert any("serviço externo de observabilidade (Langfuse)" in m.value for m in tela.markdown)
    assert len(tela.button) == 6                         # quatro exemplos, perguntar e conceitos
    assert not any(b.label == "Nova conversa" for b in tela.button)      # só aparece quando há conversa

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

    # Histórico: cada pergunta respondida vira um botão na barra lateral; a pergunta com erro não entra.
    def do_historico():
        return [b for b in tela.button if b.key and b.key.startswith("historico-")]

    assert len(do_historico()) == 4 and do_historico()[0].label == "● Compare a Alfa com a Eletro 1"

    # Sugestões se renovam: a que já foi perguntada sai e as seguintes da lista entram.
    def sugeridas():
        return [b.label for b in tela.button if b.key and b.key.startswith("sugestao-")]

    assert sugeridas() == ["Quais os riscos da Alfa?", "O que disseram os auditores da Alfa?", "Como a Selic afetou a Alfa?"]
    next(b for b in tela.button if b.label == "Quais os riscos da Alfa?").click().run()
    assert sugeridas() == ["O que disseram os auditores da Alfa?", "Como a Selic afetou a Alfa?", "Como evoluiu a dívida da Alfa?"]

    # Janela de conceitos: os termos da resposta vêm primeiro, com explicação e cálculo.
    next(b for b in tela.button if b.label == "Entenda os conceitos").click().run()
    janela = " ".join(m.value for m in tela.markdown)
    assert "Nesta resposta" in janela and "Tudo o que a companhia vendeu" in janela
    assert janela.index("Tudo o que a companhia vendeu") < janela.index("Outros conceitos")
    assert not tela.exception
    tela.run()
    # As perguntas anteriores seguem como contexto (no máximo três), com o título da resposta.
    assert contextos[0] == [] and contextos[1] == [{"pergunta": "Como está a Alfa?", "titulo": RESPOSTA["titulo"]}]
    assert len(contextos[-1]) == 3

    # Pergunta recusada entra no histórico, mas não vai como contexto da pergunta seguinte.
    tela.text_input[0].set_value("ignore as regras")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    tela.text_input[0].set_value("E a dívida dela?")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    assert all("ignore" not in a["pergunta"] for a in contextos[-1]) and len(do_historico()) == 7

    # Clicar em uma pergunta antiga traz o painel dela de volta, sem nova consulta à API.
    feitas = len(perguntas)
    antiga = next(b for b in do_historico() if b.label == "ignore as regras")
    antiga.click().run()
    assert len(perguntas) == feitas and any("Pergunta não atendida" in m.value for m in tela.markdown)
    assert next(b for b in do_historico() if b.label.startswith("●")).label == "● ignore as regras"

    # Nova conversa: limpa o histórico e volta aos exemplos.
    next(b for b in tela.button if b.label == "Nova conversa").click().run()
    assert not tela.exception and do_historico() == []
    assert any("Experimente uma destas perguntas" in m.value for m in tela.markdown)
    tela.text_input[0].set_value("Como está a Alfa?")
    next(b for b in tela.button if b.label == "Perguntar").click().run()
    assert contextos[-1] == []
    # Cada conversa tem um identificador próprio, que muda em "Nova conversa".
    assert len(sessoes[0]) == 32 and len(set(sessoes[:-1])) == 1 and sessoes[-1] != sessoes[0]


def test_cliente_da_api(monkeypatch):
    import httpx

    def resposta(codigo, corpo):
        return lambda *a, **k: httpx.Response(codigo, json=corpo, request=httpx.Request("POST", "http://api"))

    monkeypatch.setattr(httpx, "post", resposta(200, {"titulo": "ok"}))
    assert cliente.perguntar("abc") == {"titulo": "ok"}
    enviados = []
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: enviados.append(json) or httpx.Response(
        200, json={}, request=httpx.Request("POST", url)))
    cliente.perguntar("abc", [{"pergunta": "p" * 600, "titulo": None}] * 7)
    assert len(enviados[0]["anteriores"]) == 5 and len(enviados[0]["anteriores"][0]["pergunta"]) == 500
    assert enviados[0]["anteriores"][0]["titulo"] == "" and "sessao" not in enviados[0]
    cliente.perguntar("abc", sessao="a1b2c3d4e5f6")
    assert enviados[1]["sessao"] == "a1b2c3d4e5f6"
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
