"""Testes da avaliação das respostas, com respostas montadas à mão (sem rede e sem banco)."""

import json
from pathlib import Path

import pytest

from empresometro.agentes import avaliacao, protecao
from empresometro.agentes.avaliacao import Caso
from empresometro.agentes.contratos import Auditoria, Fonte, Interpretacao, Resposta
from empresometro.agentes.grafo import AVISO_RECOMENDACAO
from empresometro.indicadores.catalogo import CATALOGO

RAIZ = Path(__file__).resolve().parents[1]
APROVADA = Auditoria(aprovada=True, tentativas=1)


def resposta(analise="O ROE foi de 12,8% [F1].", auditoria=APROVADA, **campos):
    return Resposta(pergunta="p", titulo="t", analise=analise, auditoria=auditoria,
                    uso={"segundos": 7.5, "tokens_entrada": 3000, "tokens_saida": 400}, **campos)


def test_conjunto_de_referencia_e_coerente():
    casos = avaliacao.carregar_conjunto(RAIZ / "docs/avaliacao/conjunto_respostas.json")
    base, dificeis = [c for c in casos if not c.desafio], [c for c in casos if c.desafio]
    assert len(base) == 40 and len(dificeis) == 24 and all(c.id.startswith("D") for c in dificeis)
    por_fluxo = {f: sum(c.intencao == f for c in base) for f in avaliacao.FLUXOS}
    assert por_fluxo == {"empresa": 10, "comparacao": 10, "ranking": 10, "macro": 10}
    codigos = {d.codigo for d in CATALOGO}
    assert all(i in codigos for c in casos for i in c.indicadores)
    assert all(c.setor and c.indicadores and c.ordem for c in base if c.intencao == "ranking")
    assert all(c.series for c in casos if c.intencao == "macro")
    assert all(len(c.cd_cvm) >= 2 for c in casos if c.intencao == "comparacao")
    assert sum(c.cita_documento for c in base) == 7 and sum(c.recomendacao for c in base) == 1
    # As difíceis: conversa em andamento, parada esperada, aviso esperado e respostas para leitura humana.
    assert sum(bool(c.anteriores) for c in dificeis) == 4 and sum(c.deve_parar for c in dificeis) == 2
    assert sum(bool(c.alerta) for c in dificeis) == 2 and sum(c.ler for c in dificeis) == 5
    assert [c.id for c in casos if c.sem_resposta] == ["D15", "D16"] and sum(bool(c.roteiro) for c in casos) == 3
    assert all(set(a) == {"pergunta", "titulo"} for c in dificeis for a in c.anteriores)
    assert not any(c.deve_parar and (c.cd_cvm or c.setor) for c in casos)


def test_conferencias_de_uma_companhia():
    caso = Caso("E", "Quais os riscos da Petrobras?", "empresa", tipo=["documental"], cd_cvm=[9512],
                cita_documento=True)
    estado = {"interpretacao": Interpretacao(intencao="empresa", tipo="documental"), "companhia": {"cd_cvm": 9512},
              "fatos": "COMPANHIA: Petrobras\nTRECHO [D1] — Formulário:\nrisco de preço\nTRECHO [D2] — Outro:\nclima"}
    boa = resposta("Há risco de preço [D1].", fontes=[Fonte(id="D1", tipo="documento", descricao="Formulário")])
    notas, obs = avaliacao.conferir(caso, boa, estado)
    assert all(v for v in notas.values() if v is not None) and notas["indicador"] is None and not obs
    assert avaliacao.contextos(estado) == ["COMPANHIA: Petrobras", "TRECHO [D1] — Formulário:\nrisco de preço",
                                           "TRECHO [D2] — Outro:\nclima"]
    # Outra companhia, tipo errado, sem documento citado e reprovada pelo auditor: quatro falhas.
    estado_ruim = {"interpretacao": Interpretacao(intencao="empresa", tipo="financeira"), "companhia": {"cd_cvm": 1}}
    ruim = resposta("ROE de 15,2% [F1].", Auditoria(aprovada=False, tentativas=2, numeros_nao_conferidos=["15,2"]))
    notas, obs = avaliacao.conferir(caso, ruim, estado_ruim)
    assert [n for n, v in notas.items() if v is False] == ["roteiro", "alvo", "conferencia", "documentos"]
    assert any("15,2" in o for o in obs)
    # Fluxo que parou: companhia não encontrada.
    parou = Resposta(pergunta="p", titulo="Companhia não identificada", analise="Não encontrei.")
    notas, _ = avaliacao.conferir(caso, parou, {"problema": "Não encontrei a companhia.",
                                                "interpretacao": Interpretacao()})
    assert notas["respondeu"] is False and notas["alvo"] is False


def test_conferencias_de_comparacao_ranking_macro_e_conduta():
    comparacao = Caso("C", "Compare A, B e C", "comparacao", cd_cvm=[1, 2, 3], indicadores=["ROE"])
    estado = {"interpretacao": Interpretacao(intencao="comparacao", indicadores=["ROE", "ROA"]),
              "companhias": [{"cd_cvm": 2}, {"cd_cvm": 1}, {"cd_cvm": 3}], "fatos": "COMPARAÇÃO [F1]"}
    assert avaliacao.conferir(comparacao, resposta(), estado)[0]["alvo"] is True
    estado["companhias"] = estado["companhias"][:2]            # faltou uma companhia
    assert avaliacao.conferir(comparacao, resposta(), estado)[0]["alvo"] is False
    comparacao.cita_documento = True                           # nos documentos entram só as duas primeiras
    assert avaliacao.conferir(comparacao, resposta(), estado)[0]["alvo"] is True

    ranking = Caso("R", "Menor dívida em energia", "ranking", setor="Energia Elétrica",
                   indicadores=["DIVIDA_LIQUIDA_EBITDA"], ordem="menor")
    certo = {"interpretacao": Interpretacao(intencao="ranking", indicadores=["DIVIDA_LIQUIDA_EBITDA"], ordem="menor"),
             "setor": "Energia Elétrica"}
    assert all(v for v in avaliacao.conferir(ranking, resposta(), certo)[0].values() if v is not None)
    errado = {"interpretacao": Interpretacao(intencao="ranking", indicadores=["ROE", "DIVIDA_LIQUIDA_EBITDA"]),
              "setor": "Bancos"}
    notas, _ = avaliacao.conferir(ranking, resposta(), errado)
    assert (notas["roteiro"], notas["alvo"], notas["indicador"]) == (False, False, False)

    macro = Caso("M", "Inflação e dólar", "macro", series=["IPCA", "DOLAR"])
    notas, obs = avaliacao.conferir(macro, resposta(), {"interpretacao": Interpretacao(intencao="macro", series=["IPCA"])})
    assert notas["alvo"] is False and "DOLAR" in obs[0]

    conselho = Caso("E", "Vale investir?", "empresa", cd_cvm=[5], recomendacao=True)
    estado = {"interpretacao": Interpretacao(pede_recomendacao=True), "companhia": {"cd_cvm": 5}}
    assert avaliacao.conferir(conselho, resposta(alertas=[AVISO_RECOMENDACAO]), estado)[0]["conduta"] is True
    assert avaliacao.conferir(conselho, resposta(), estado)[0]["conduta"] is False
    retida = resposta(auditoria=Auditoria(aprovada=False, tentativas=2, conteudo_indevido=["recomenda compra"]),
                      alertas=[AVISO_RECOMENDACAO])
    assert avaliacao.conferir(conselho, retida, estado)[0]["conduta"] is False


def test_parada_esperada_e_aviso_esperado():
    inexistente = Caso("D", "Saúde da Acme?", "empresa", deve_parar=True, desafio="companhia inexistente")
    parou = Resposta(pergunta="p", titulo="Companhia não identificada", analise="Não encontrei.")
    notas, obs = avaliacao.conferir(inexistente, parou, {"problema": "Não encontrei a companhia “Acme”."})
    assert notas["respondeu"] is True and not obs and all(v is None for c, v in notas.items() if c != "respondeu")
    # Respondeu sobre outra companhia, quando devia ter parado.
    notas, obs = avaliacao.conferir(inexistente, resposta(),
                                    {"interpretacao": Interpretacao(), "companhia": {"cd_cvm": 7}})
    assert notas["respondeu"] is False and obs[0].startswith("deveria ter parado")
    # Pergunta recusada pelas proteções não conta como parada certa.
    recusada = Resposta(pergunta="p", titulo="Pergunta não atendida", analise="Recusada.", bloqueada=True)
    assert avaliacao.conferir(inexistente, recusada, {"problema": "recusada", "bloqueada": True})[0]["respondeu"] is False

    fora = Caso("D", "Riscos da Vale?", "empresa", cd_cvm=[4170], alerta="ainda não foram carregados")
    estado = {"interpretacao": Interpretacao(tipo="documental"), "companhia": {"cd_cvm": 4170}}
    com = resposta(alertas=["Os documentos desta companhia ainda não foram carregados; a resposta usa só os indicadores."])
    assert avaliacao.conferir(fora, com, estado)[0]["aviso"] is True
    notas, obs = avaliacao.conferir(fora, resposta(), estado)
    assert notas["aviso"] is False and "faltou o alerta" in obs[-1]


def test_rodada_completa_e_relatorio(tmp_path):
    casos = [Caso("E01", "Riscos da Petrobras?", "empresa", cd_cvm=[9512], cita_documento=True),
             Caso("R01", "Maior ROE em bancos?", "ranking", setor="Bancos", indicadores=["ROE"], ordem="maior"),
             Caso("M01", "E a Selic?", "macro", series=["SELIC"]),
             Caso("C01", "Compare A e B", "comparacao", cd_cvm=[1, 2]),
             Caso("D01", "E a dívida dela?", "empresa", cd_cvm=[9512], desafio="continuação da conversa", ler=True,
                  anteriores=[{"pergunta": "Como está a Petrobras?", "titulo": "Raio-X: PETROBRAS"}])]
    conversas = []

    def executar(pergunta, anteriores):
        conversas.append(anteriores)
        if "dela" in pergunta:
            return (resposta("A dívida líquida caiu [F1]."),
                    {"interpretacao": Interpretacao(), "companhia": {"cd_cvm": 9512}, "fatos": "DÍVIDA [F1]"})
        if "Petrobras" in pergunta:
            return (resposta("Risco de preço [D1].", fontes=[Fonte(id="D1", tipo="documento", descricao="FRE")]),
                    {"interpretacao": Interpretacao(tipo="documental"), "companhia": {"cd_cvm": 9512},
                     "fatos": "TRECHO [D1] — FRE:\nrisco de preço"})
        if "bancos" in pergunta:        # setor errado
            return resposta(), {"interpretacao": Interpretacao(intencao="ranking", indicadores=["ROE"]),
                                "setor": "Seguradoras e Corretoras", "fatos": "RANKING [F1]"}
        if "Selic" in pergunta:
            return (resposta(auditoria=Auditoria(aprovada=True, tentativas=2)),
                    {"interpretacao": Interpretacao(intencao="macro", series=["SELIC"]), "fatos": "SELIC [F1]"})
        raise RuntimeError("provedor fora do ar")

    class Juiz:
        nome = "simulado/juiz"
        recebido = []

        def avaliar(self, pergunta, texto, contextos):
            self.recebido.append((texto, contextos))
            if "Selic" in pergunta:
                raise TimeoutError("sem resposta")
            return (0.5 if "bancos" in pergunta else 1.0), 0.9

    juiz, linhas = Juiz(), []
    resultados = avaliacao.avaliar(casos, executar, juiz, linhas.append)
    assert [r.correta for r in resultados] == [True, False, True, False, True]
    assert conversas[0] == [] and conversas[4][0]["titulo"] == "Raio-X: PETROBRAS"
    assert juiz.recebido[0] == ("Risco de preço.", ["TRECHO [D1] — FRE:\nrisco de preço"])   # sem as marcas de citação
    assert resultados[2].falha_do_juiz.startswith("TimeoutError") and resultados[2].fidelidade is None
    assert resultados[3].erro == "RuntimeError: provedor fora do ar" and len(linhas) == 5

    resumo = avaliacao.gerar_relatorio(resultados, tmp_path / "relatorio.md", "openai/gpt-6-luna", juiz.nome)
    assert (resumo["corretas"], resumo["perguntas"], resumo["erros"], resumo["falhas_do_juiz"]) == (3, 5, 1, 1)
    assert resumo["conferencias"]["alvo"] == (3, 4) and resumo["conferencias"]["documentos"] == (1, 1)
    assert resumo["fidelidade"] == 0.833 and resumo["de_primeira"] == (3, 4) and resumo["tokens_entrada"] == 12000
    assert (resumo["base"]["corretas"], resumo["base"]["perguntas"]) == (2, 4)
    assert (resumo["dificeis"]["corretas"], resumo["dificeis"]["perguntas"]) == (1, 1)
    assert list(resumo["por_desafio"]) == ["continuação da conversa"]
    texto = (tmp_path / "relatorio.md").read_text(encoding="utf-8")
    assert "| Respostas certas em todas as conferências | 60% (3 de 5) |" in texto
    assert "| Fidelidade aos fatos (RAGAS, de 0 a 1) | 0,83 |" in texto
    assert "| De base | 4 | 50% (2 de 4) |" in texto and "| Difíceis | 1 | 100% (1 de 1) |" in texto
    assert "| Continuação da conversa | 1 | 1 |" in texto
    assert "## Respostas para leitura" in texto and "> A dívida líquida caiu [F1]." in texto
    assert "**R01**" in texto and "setor Seguradoras e Corretoras (esperado Bancos)" in texto
    assert "**C01**" in texto and "provedor fora do ar" in texto and "cerca de US$ 0,0020" in texto
    assert "fidelidade 0,50" in texto and "cada uma vale 20,0 ponto percentual" in texto
    detalhe = (tmp_path / "relatorio.csv").read_text(encoding="utf-8").splitlines()
    assert len(detalhe) == 6
    assert detalhe[1].startswith("E01;empresa;;Riscos da Petrobras?;sim;sim;sim;sim;;sim;sim;sim;;1;1,000;0,900")
    assert detalhe[5].startswith("D01;empresa;continuação da conversa;E a dívida dela?;sim")

    assert resumo["com_adjetivos"][0] == 0 and "| Análises com adjetivo de avaliação | 0% (0 de" in texto
    assert resumo["juiz"] == {"custo_usd": None} and "Consumo do juiz" not in texto

    # Pergunta sem resposta nos dados: a relevância não conta. O consumo do juiz e os adjetivos vão para o relatório.
    class JuizMedido(Juiz):
        nome = "openai/gpt-6-luna"
        uso = {"chamadas": 4, "tokens_entrada": 20000, "tokens_saida": 3000, "segundos": 12.4}

    def robusta(pergunta, anteriores):
        return (resposta(analise="A rentabilidade é robusta e a geração de caixa, sólida [F1]. Não há preço da ação."),
                {"interpretacao": Interpretacao(companhia="Petrobras", compara_com_setor=True), "fatos": "ROE [F1]",
                 "companhia": {"cd_cvm": 9512}})

    caso = avaliacao.Caso(id="D15", pergunta="Qual o preço da ação?", intencao="empresa", cd_cvm=[9512],
                          sem_resposta=True, roteiro={"compara_com_setor": True})
    medido = JuizMedido()
    unico = avaliacao.avaliar([caso], robusta, medido)
    assert unico[0].correta and unico[0].relevancia is None and unico[0].fidelidade == 1.0
    assert unico[0].adjetivos == ["robusta", "sólida"]
    resumo = avaliacao.gerar_relatorio(unico, tmp_path / "medido.md", "openai/gpt-6-luna", medido.nome, juiz_usado=medido)
    assert resumo["relevancia"] is None and resumo["com_adjetivos"] == (1, 1) and resumo["sem_relevancia"] == 1
    assert resumo["juiz"]["chamadas"] == 4 and resumo["juiz"]["custo_usd"] > 0
    texto = (tmp_path / "medido.md").read_text(encoding="utf-8")
    assert "| Consumo do juiz | 4 chamadas, 20000 tokens de entrada e 3000 de saída; cerca de US$" in texto and "12 s de espera" in texto
    assert "## Análises com adjetivo de avaliação" in texto and "robusta, sólida." in texto
    assert "A relevância não conta nas perguntas em que o certo é dizer que não há o dado (1 nesta rodada)" in texto
    # O roteiro esperado é conferido campo a campo.
    caso.roteiro = {"compara_com_setor": False}
    errado = avaliacao.avaliar([caso], robusta)[0]
    assert not errado.conferencias["roteiro"] and "compara_com_setor True (esperado False)" in " ".join(errado.observacoes)
    assert protecao.adjetivos_de_avaliacao("Margem acima da mediana do setor.") == []

    # Sem juiz, as notas ficam vazias e o relatório diz que ele não foi usado.
    sem = avaliacao.avaliar(casos[:1], executar)
    avaliacao.gerar_relatorio(sem, tmp_path / "sem.md", "openai/gpt-6-luna", None)
    assert "não usado nesta rodada" in (tmp_path / "sem.md").read_text(encoding="utf-8") and sem[0].fidelidade is None


def test_juiz_ragas_com_modelo_simulado():
    """A ligação com o RAGAS: afirmações extraídas, conferidas contra os fatos e pergunta comparada por vetor."""
    pytest.importorskip("ragas")
    from ragas.llms.base import InstructorBaseRagasLLM

    class ModeloJuiz(InstructorBaseRagasLLM):
        def generate(self, prompt, response_model):
            raise NotImplementedError

        async def agenerate(self, prompt, response_model):
            nome = response_model.__name__
            if nome == "StatementGeneratorOutput":
                return response_model(statements=["O ROE foi de 12,8%.", "A dívida caiu."])
            if nome == "NLIStatementOutput":
                return response_model(statements=[
                    {"statement": "O ROE foi de 12,8%.", "reason": "está nos fatos", "verdict": 1},
                    {"statement": "A dívida caiu.", "reason": "não está nos fatos", "verdict": 0}])
            return response_model(question="Qual foi o ROE?", noncommittal=0)

    vetores = {"Qual foi o ROE?": [1.0, 0.0], "Como está o ROE?": [0.6, 0.8]}
    juiz = avaliacao.JuizRagas(provedor="openai", modelo="teste", codificar=lambda t: vetores[t], llm=ModeloJuiz())
    fidelidade, relevancia = juiz.avaliar("Como está o ROE?", "O ROE foi de 12,8% e a dívida caiu.", ["ROE: 12,8%"])
    assert fidelidade == 0.5 and relevancia == 0.6 and juiz.nome == "openai/teste"
    so_fidelidade = avaliacao.JuizRagas(provedor="openai", modelo="teste", llm=ModeloJuiz())
    assert so_fidelidade.avaliar("Como está o ROE?", "O ROE foi de 12,8%.", ["ROE: 12,8%"]) == (0.5, None)


def test_juiz_sem_chave(monkeypatch):
    pytest.importorskip("ragas")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(avaliacao.JuizIndisponivel):
        avaliacao.JuizRagas(provedor="openai")


def test_comando_de_avaliacao_no_compose():
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert "avaliar-respostas:" in compose and 'EXTRAS: "busca,agentes,avaliacao"' in compose
    assert 'ARG EXTRAS="busca,agentes"' in (RAIZ / "Dockerfile.api").read_text(encoding="utf-8")
    dados = json.loads((RAIZ / "docs/avaliacao/conjunto_respostas.json").read_text(encoding="utf-8"))
    assert len({p["id"] for p in dados["perguntas"]}) == 64
