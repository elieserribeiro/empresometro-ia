"""Explicações dos conceitos em linguagem simples, para quem não é da área.

O cálculo de cada indicador continua no catálogo (`indicadores/catalogo.py`); aqui fica só o texto
que o painel mostra em "Entenda os conceitos". Não há modelo de linguagem envolvido.
"""

from __future__ import annotations

from ..indicadores.catalogo import CATALOGO
from .ferramentas import SERIES_MACRO

EXPLICACOES = {
    "RECEITA_LIQUIDA": "Tudo o que a companhia vendeu no período, já descontados impostos sobre vendas, devoluções "
                       "e abatimentos. Mostra o tamanho do negócio.",
    "LUCRO_BRUTO": "A receita líquida menos o custo de produzir ou comprar o que foi vendido. Ainda não desconta "
                   "despesas administrativas, juros e impostos.",
    "EBIT": "O resultado das operações antes dos juros e dos impostos sobre o lucro. Mostra quanto o negócio gera "
            "por si, sem o efeito das dívidas.",
    "EBITDA": "O resultado operacional antes de juros, impostos, depreciação e amortização. É usado como uma "
              "aproximação do caixa gerado pelas operações.",
    "LUCRO_LIQUIDO": "O que sobra depois de todos os custos, despesas, juros e impostos. Quando é negativo, a "
                     "companhia teve prejuízo no período.",
    "ATIVO_TOTAL": "Tudo o que a companhia possui ou tem a receber: caixa, estoques, máquinas, imóveis, "
                   "participações em outras empresas.",
    "PATRIMONIO_LIQUIDO": "A parte da companhia que pertence aos acionistas: o ativo total menos todas as dívidas "
                          "e obrigações.",
    "CAIXA_E_APLICACOES": "Dinheiro disponível e aplicações financeiras que podem ser resgatadas em pouco tempo.",
    "MARGEM_BRUTA": "De cada R$ 100 vendidos, quanto sobra depois do custo do que foi vendido.",
    "MARGEM_EBITDA": "De cada R$ 100 vendidos, quanto vira EBITDA. Margens maiores indicam uma operação mais "
                     "rentável; a comparação faz mais sentido entre companhias do mesmo setor.",
    "MARGEM_EBIT": "De cada R$ 100 vendidos, quanto sobra como resultado operacional, antes de juros e impostos.",
    "MARGEM_LIQUIDA": "De cada R$ 100 vendidos, quanto sobra como lucro líquido. Quando é negativa, houve prejuízo.",
    "ROE": "O lucro do período comparado ao dinheiro dos acionistas na companhia. Um ROE de 15% significa R$ 15 de "
           "lucro para cada R$ 100 de patrimônio. Patrimônio muito pequeno pode inflar o número.",
    "ROA": "O lucro do período comparado a tudo o que a companhia possui. Mostra a eficiência no uso dos ativos.",
    "ROIC": "O resultado das operações, depois dos impostos, comparado ao capital investido no negócio (dos "
            "acionistas e dos credores).",
    "CRESCIMENTO_RECEITA": "Quanto a receita líquida aumentou ou diminuiu em relação ao período anterior.",
    "CRESCIMENTO_LUCRO": "Quanto o lucro líquido aumentou ou diminuiu em relação ao período anterior.",
    "CRESCIMENTO_PATRIMONIO": "Quanto o patrimônio líquido aumentou ou diminuiu em relação ao período anterior.",
    "CAGR_RECEITA": "O ritmo médio de crescimento da receita por ano, ao longo de toda a janela de dados.",
    "DIVIDA_BRUTA": "A soma de empréstimos, financiamentos, debêntures e arrendamentos, de curto e de longo prazo.",
    "DIVIDA_LIQUIDA": "A dívida bruta menos o caixa e as aplicações. Quando é negativa, a companhia tem mais caixa "
                      "do que dívida.",
    "DIVIDA_LIQUIDA_EBITDA": "Quantos anos de EBITDA seriam necessários para pagar a dívida líquida. Quanto maior, "
                             "mais endividada a companhia em relação ao que gera.",
    "DIVIDA_LIQUIDA_PL": "A dívida líquida comparada ao patrimônio dos acionistas.",
    "COBERTURA_JUROS": "Quantas vezes o resultado operacional paga as despesas com juros. Abaixo de 1, o resultado "
                       "das operações não cobre os juros.",
    "ENDIVIDAMENTO_GERAL": "A parte dos ativos que é financiada por terceiros (dívidas e outras obrigações).",
    "LIQUIDEZ_CORRENTE": "O que a companhia tem a receber em até um ano, comparado ao que tem a pagar no mesmo "
                         "prazo. Abaixo de 1, as obrigações de curto prazo superam os recursos de curto prazo.",
    "LIQUIDEZ_SECA": "Como a liquidez corrente, mas sem contar os estoques, que podem demorar a virar dinheiro.",
    "LIQUIDEZ_IMEDIATA": "O caixa e as aplicações comparados ao que a companhia tem a pagar em até um ano.",
    "CAPITAL_DE_GIRO": "Os recursos de curto prazo menos as obrigações de curto prazo. É a folga para tocar a "
                       "operação do dia a dia.",
    "FLUXO_CAIXA_OPERACIONAL": "O dinheiro que de fato entrou ou saiu por causa das operações. Pode diferir do lucro, "
                               "que inclui itens que não mexem no caixa.",
    "FLUXO_CAIXA_LIVRE": "O caixa das operações menos os investimentos em máquinas, instalações e intangíveis.",
    "CONVERSAO_DE_CAIXA": "Quanto do EBITDA virou caixa das operações.",
    "RESULTADO_INTERMEDIACAO": "Em bancos, o que se ganha emprestando e aplicando menos o que se paga para captar "
                               "dinheiro e as perdas com crédito.",
    "MARGEM_INTERMEDIACAO": "Em bancos, a parte das receitas de intermediação que sobra depois dos custos de "
                            "captação e das perdas com crédito.",
    "INDICE_EFICIENCIA": "Em bancos, quanto se gasta para gerar cada R$ 100 de receita. Quanto menor, mais eficiente.",
    "ALAVANCAGEM": "Em bancos, quantas vezes o ativo total é maior que o patrimônio dos acionistas.",
    "INDICE_BASILEIA": "O capital do banco comparado aos riscos que ele assume. É a principal medida de solidez "
                       "exigida pelo Banco Central.",
    "INDICE_CAPITAL_PRINCIPAL": "A parte do índice de Basileia formada pelo capital de melhor qualidade (ações e "
                                "lucros retidos).",
    "INDICE_CAPITAL_NIVEL_I": "O capital principal mais instrumentos que absorvem perdas com o banco em "
                              "funcionamento, comparado aos riscos assumidos.",
    "RAZAO_ALAVANCAGEM": "O capital de nível I comparado à exposição total do banco, sem ponderar pelo risco.",
    "INADIMPLENCIA": "A parte da carteira de crédito com pagamento em atraso relevante.",
    "ATIVOS_PROBLEMATICOS": "A parte da carteira de crédito com atraso relevante ou com indícios de que não será "
                            "paga integralmente.",
}

EXPLICACOES_MACRO = {
    "SELIC": ("Taxa Selic", "A taxa básica de juros da economia, definida pelo Banco Central. Quando sobe, o crédito "
                            "e as dívidas das empresas tendem a ficar mais caros."),
    "IPCA": ("IPCA (inflação)", "O índice oficial de inflação do país, calculado pelo IBGE. Mostra quanto os preços "
                                "ao consumidor subiram em 12 meses."),
    "DOLAR": ("Dólar comercial", "O preço do dólar em reais. Afeta companhias que exportam, importam ou têm dívida "
                                 "em moeda estrangeira."),
    "PIB": ("PIB", "A soma de tudo o que o país produziu. A variação real mostra se a economia cresceu ou encolheu, "
                   "já descontada a inflação."),
    "DESEMPREGO": ("Taxa de desocupação", "A parte das pessoas que procuram trabalho e não encontram."),
    "JUROS_CREDITO": ("Taxa média de juros do crédito", "A taxa média cobrada nos empréstimos a pessoas e empresas."),
    "INADIMPLENCIA": ("Inadimplência do crédito (país)", "A parte dos empréstimos do sistema financeiro com atraso "
                                                         "superior a 90 dias."),
    "VAREJO": ("Volume de vendas no varejo", "Índice do IBGE que acompanha a quantidade vendida pelo comércio."),
    "INDUSTRIA": ("Produção industrial", "Índice do IBGE que acompanha a quantidade produzida pela indústria."),
}

GERAIS = [
    ("Mediana do setor", "O valor do meio entre as companhias do setor: metade está acima e metade abaixo. É menos "
                         "afetada por casos extremos do que a média.", None),
    ("12 meses", "A soma dos quatro últimos trimestres divulgados. Permite ver um ano completo sem esperar o "
                 "fechamento do exercício.", None),
    ("Exercício", "O ano contábil da companhia, que na maioria dos casos vai de janeiro a dezembro.", None),
]


def conceitos() -> list[dict]:
    """Todos os conceitos: indicadores do catálogo, séries macroeconômicas e termos gerais."""
    itens = [{"termo": d.nome, "grupo": d.grupo, "explicacao": EXPLICACOES[d.codigo], "calculo": d.formula,
              "observacao": d.observacao, "codigo": d.codigo} for d in CATALOGO]
    for codigo, (termo, explicacao) in EXPLICACOES_MACRO.items():
        fonte, serie, nome, unidade, _ = SERIES_MACRO[codigo]
        itens.append({"termo": termo, "grupo": "Macroeconomia", "explicacao": explicacao,
                      "calculo": f"{nome}; fonte: {fonte}, série {serie}", "observacao": None, "codigo": codigo})
    itens += [{"termo": t, "grupo": "Termos gerais", "explicacao": e, "calculo": c, "observacao": None, "codigo": None}
              for t, e, c in GERAIS]
    return itens
