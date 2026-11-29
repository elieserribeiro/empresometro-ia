"""Monta o conjunto de perguntas de referência para avaliar a busca nos documentos do piloto.

Cada pergunta indica, por um critério legível, quais documentos do catálogo a respondem.
O script aplica os critérios ao catálogo exportado do banco
(`docs/documentos/catalogo_piloto.csv`) e grava:

- `docs/avaliacao/conjunto_piloto.json`: as perguntas com as chaves dos documentos relevantes;
- `docs/avaliacao/conjunto_piloto.md`: a mesma lista em formato de leitura, para revisão.

Tipos de pergunta:
- evento: um fato relevante ou comunicado específico (vale qualquer documento sobre o evento);
- tema: uma seção do Formulário de Referência (vale a seção de qualquer ano);
- parecer: um relatório de auditor, comitê de auditoria ou conselho fiscal de um exercício.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

CATALOGO = Path("docs/documentos/catalogo_piloto.csv")
SAIDA_JSON = Path("docs/avaliacao/conjunto_piloto.json")
SAIDA_MD = Path("docs/avaliacao/conjunto_piloto.md")
csv.field_size_limit(10**9)


def evento(*termos, palavras=(), desde=None):
    """Documentos do IPE cujo título contém algum dos termos, ou alguma das palavras inteiras.

    Os termos ignoram maiúsculas e acentos; as palavras precisam aparecer isoladas
    (por exemplo, "Vale" não casa com "Valença").
    """
    return {"fonte": "IPE", "titulo_contem": list(termos), "palavras": list(palavras), "desde": desde}


def tema(*secoes):
    """Seções do Formulário de Referência, de qualquer ano."""
    return {"fonte": "FRE", "secoes": list(secoes)}


def parecer(*tipos, exercicio):
    """Pareceres e relatórios da DFP de um exercício."""
    return {"fonte": "PARECER", "tipos": list(tipos), "exercicio": exercicio}


AUDITOR = "Relatório do Auditor Independente"
CONSELHO_FISCAL = "Parecer do Conselho Fiscal ou Órgão Equivalente"
COMITE = ("Relatório Resumido do Comitê de Auditoria", "Parecer ou Relatório Resumido, se houver, do Comitê de Auditoria")

# (prefixo do nome da companhia no catálogo, [(tipo, pergunta, critério), ...])
PERGUNTAS = [
    ("AZZAS 2154", [
        ("evento", "Quando foi concluída a associação entre a Arezzo e o Grupo Soma e em que condições?", evento("soma")),
        ("tema", "Como funciona a política de remuneração dos administradores da Azzas?", tema("Politica pratica remuneracao")),
        ("evento", "Qual nova denominação social a companhia adotou na reforma do estatuto?", evento("denominação social")),
    ]),
    ("BANCO DO BRASIL", [
        ("evento", "O Banco do Brasil vendeu parte da sua participação na Kepler Weber?", evento("kepler")),
        ("tema", "Como o Banco do Brasil faz a gestão dos seus riscos?", tema("Descricao gerenciamento riscos")),
        ("parecer", "O que diz o relatório do auditor independente sobre as demonstrações de 2025 do Banco do Brasil?",
         parecer(AUDITOR, exercicio=2025)),
    ]),
    ("CIA SANEAMENTO", [
        ("evento", "Como foi conduzido o processo de privatização da Sabesp?", evento("desestatiza")),
        ("tema", "Como a regulação do setor de saneamento afeta os negócios da Sabesp?", tema("Efeitos regulacao estatal")),
        ("evento", "A Sabesp venceu a licitação para os serviços de água e esgoto de Olímpia?", evento("olímpia")),
    ]),
    ("COMPANHIA BRASILEIRA DE DISTRIBUI", [
        ("evento", "Por que o GPA iniciou uma arbitragem contra o Grupo Casino?", evento("arbitragem", desde="2025-01-01")),
        ("tema", "Quais processos judiciais relevantes o GPA enfrenta?", tema("Processos nao sigilosos", "Contingencias relevantes")),
        ("parecer", "O que o comitê de auditoria do GPA relatou sobre o exercício de 2024?", parecer(*COMITE, exercicio=2024)),
    ]),
    ("COSAN", [
        ("evento", "Como a Compass comprou a Gaspetro?", evento("gaspetro")),
        ("tema", "Como é a estrutura do grupo econômico da Cosan e das suas controladas?",
         tema("Organograma acionistas grupo economico", "Atividades emissor controladas")),
        ("evento", "A Cosan comprou ou vendeu participação na Vale?", evento(palavras=["Vale"])),
    ]),
    ("EMBRAER", [
        ("evento", "Como foi a combinação de negócios da Eve com a Zanite?", evento("zanite")),
        ("tema", "Como a variação do câmbio afeta os resultados da Embraer?", tema("Descricao riscos mercado", "Descricao fatores risco")),
        ("parecer", "Quais foram os principais assuntos de auditoria nas demonstrações de 2024 da Embraer?",
         parecer(AUDITOR, exercicio=2024)),
    ]),
    ("GERDAU", [
        ("evento", "A Gerdau conseguiu excluir o ICMS da base de cálculo do PIS e da Cofins?", evento("icms")),
        ("tema", "Quais são as práticas ambientais, sociais e de governança da Gerdau?", tema("Info asg")),
        ("parecer", "Qual foi a opinião do conselho fiscal da Gerdau sobre as contas de 2024?",
         parecer(CONSELHO_FISCAL, exercicio=2024)),
    ]),
    ("GRUPO CASAS BAHIA", [
        ("evento", "Por que o Grupo Casas Bahia pediu recuperação judicial?", evento("recuperação judicial")),
        ("tema", "Como a diretoria avalia o endividamento e a situação financeira da Casas Bahia?",
         tema("Condicoes financeiras patrimoniais")),
        ("parecer", "O auditor da Casas Bahia fez ressalva ou alerta sobre continuidade nas demonstrações de 2025?",
         parecer(AUDITOR, exercicio=2025)),
    ]),
    ("IRB", [
        ("evento", "Que acordo o IRB fez com o Departamento de Justiça dos Estados Unidos?", evento("doj")),
        ("tema", "Como é o programa de integridade e compliance do IRB?", tema("Programa integridade")),
        ("parecer", "O conselho fiscal do IRB se manifestou favoravelmente sobre as demonstrações de 2023?",
         parecer(CONSELHO_FISCAL, exercicio=2023)),
    ]),
    ("ITAÚ UNIBANCO", [
        ("evento", "O Itaú vendeu sua operação bancária na Argentina?", evento("argentina")),
        ("tema", "Quais projeções o Itaú divulga ao mercado e com quais premissas?",
         tema("Projecoes divulgadas premissas", "Acompanhamento projecoes")),
        ("parecer", "O que o comitê de auditoria do Itaú relatou sobre o exercício de 2025?", parecer(*COMITE, exercicio=2025)),
    ]),
    ("JBS", [
        ("evento", "Como a JBS entrou no mercado de ovos?", evento("mantiqueira", palavras=["ovos", "OVOS"])),
        ("tema", "Em quais países e mercados a JBS produz e vende seus produtos?",
         tema("Producao comercializacao mercados", "Info segmentos operacionais")),
        ("evento", "Por que a JBS decidiu listar suas ações também na bolsa de Nova York?", evento("listagem", "nyse")),
    ]),
    ("LIGHT", [
        ("evento", "A Light chegou a um acordo com os credores dos títulos emitidos no exterior?", evento("bondholders")),
        ("tema", "Quais são os principais fatores de risco da Light?", tema("Descricao5principais fatores risco", "Descricao fatores risco")),
        ("parecer", "O auditor da Light registrou incerteza sobre a continuidade operacional nas demonstrações de 2023?",
         parecer(AUDITOR, exercicio=2023)),
    ]),
    ("NEOENERGIA", [
        ("evento", "Qual foi o resultado da oferta pública para fechar o capital da Neoenergia?",
         evento("opa", "oferta pública de aquisição", "conversão", desde="2026-01-01")),
        ("tema", "Quais são os segmentos de negócio da Neoenergia?", tema("Info segmentos operacionais")),
        ("parecer", "Qual foi a opinião do auditor independente sobre as demonstrações de 2024 da Neoenergia?",
         parecer(AUDITOR, exercicio=2024)),
    ]),
    ("PETRÓLEO BRASILEIRO", [
        ("evento", "Para quem a Petrobras vendeu o campo de Papa-Terra?", evento("papa-terra")),
        ("tema", "Como a Petrobras define a distribuição de dividendos aos acionistas?", tema("Destinacao resultados")),
        ("parecer", "Quais foram os principais assuntos de auditoria nas demonstrações de 2025 da Petrobras?",
         parecer(AUDITOR, exercicio=2025)),
    ]),
    ("REDE D'OR", [
        ("evento", "Como foi a combinação de negócios da Rede D'Or com a SulAmérica?", evento("sulamérica")),
        ("tema", "Quantos empregados a Rede D'Or tem e como é a sua força de trabalho?", tema("Descricao rh")),
        ("evento", "A Rede D'Or comprou o Hospital Santa Isabel?", evento("santa isabel")),
    ]),
    ("SIMPAR", [
        ("evento", "A Simpar desdobrou suas ações? Em que proporção?", evento("desdobramento")),
        ("tema", "Qual é a história da Simpar e como ela se formou?", tema("Historico emissor")),
        ("evento", "Por que a Simpar comprou a Autostar?", evento("autostar")),
    ]),
    ("TELEFÔNICA BRASIL", [
        ("evento", "Como a Vivo comprou parte da operação móvel da Oi?", evento(palavras=["Oi"])),
        ("tema", "Como é a relação da Telefônica Brasil com os sindicatos?", tema("Relacao emissor sindicato")),
        ("evento", "O que muda com a adaptação das concessões de telefonia fixa para autorização?", evento("stfc")),
    ]),
    ("TOTVS", [
        ("evento", "Como funciona a joint venture da TOTVS com o Itaú para serviços financeiros?", evento("techfin")),
        ("tema", "Como funciona o plano de remuneração baseado em ações da TOTVS?", tema("Plano remuneracao baseado acoes")),
        ("evento", "Quando a TOTVS comprou a RD Station?", evento("aquisição da rd station")),
    ]),
    ("VIBRA", [
        ("evento", "Como a Vibra adquiriu o controle da Comerc?", evento(palavras=["Comerc", "COMERC"])),
        ("tema", "Qual é a política da Vibra para transações com partes relacionadas?", tema("Regras politicas praticas")),
        ("evento", "A Vibra deixou de ser sócia da Zeg Biogás?", evento("zeg", desde="2025-01-01")),
    ]),
    ("VOTORANTIM CIMENTOS", [
        ("evento", "Que negociação a Votorantim Cimentos teve com o CADE?", evento("cade")),
        ("tema", "Onde são negociados os valores mobiliários da Votorantim Cimentos?", tema("Mercados negociacao br")),
        ("evento", "Quando a Votorantim Cimentos obteve o registro de companhia aberta?", evento("registro de companhia aberta")),
    ]),
]


# Acréscimos ao gabarito, revisados em 29/11/2026 lendo os 5 primeiros resultados da busca
# híbrida nas perguntas que ela errou (docs/avaliacao/relatorio_piloto_revisao.md). Critério:
# só entra o documento cujo trecho responde à pergunta por si só, não o que apenas trata do
# mesmo assunto. Como a revisão olhou só os resultados da busca híbrida, os acréscimos
# favorecem essa busca na comparação com as outras.
ACRESCIMOS = {
    "P07": [
        ("014443IPE191220250136408283-82:1", "Apresentação institucional resume a privatização: duração de 8 meses, novo modelo de concessão, Equatorial com 15% e oferta que reduziu o Estado de 50% para 18%."),
        ("157029:v21:ComentariosDiretores/CondicoesFinanceirasPatrimoniais", "Comentário dos diretores descreve a desestatização: redução da participação do Estado, acionista de referência e novo contrato de concessão."),
    ],
    "P11": [
        ("014826IPE240920250176303752-64:1", "Fato relevante sobre medida cautelar ajuizada pelo Assaí contra o GPA e o Casino."),
    ],
    "P15": [
        ("157179:v12:ComentariosDiretores/EfeitosRelevantesDF", "Descreve a compra de 4,9% da Vale em 2022 e a venda de 4,05% em janeiro de 2025."),
        ("136131:v13:ComentariosDiretores/EfeitosRelevantesDF", "Descreve a compra de 4,9% da Vale em outubro de 2022."),
        ("157179:v12:AtividadesEmissor/AtivoRelevante", "Descreve a venda de 4,05% da Vale em janeiro de 2025."),
        ("161509:v5:AtividadesEmissor/HistoricoEmissor", "Histórico cita a compra em 2022 e as vendas em 2025 e 2026."),
    ],
    "P17": [
        ("138085:v9:ComentariosDiretores/ResultadosOperFinanceiros", "Diretoria explica que a variação cambial afeta diretamente o resultado financeiro, sendo o dólar a moeda funcional."),
        ("162209:v6:ComentariosDiretores/ResultadosOperFinanceiros", "Mesma explicação sobre o efeito do câmbio no resultado financeiro."),
        ("147260:v9:ComentariosDiretores/ResultadosOperFinanceiros", "Mesma explicação sobre o efeito do câmbio no resultado financeiro."),
        ("157011:v14:ComentariosDiretores/ResultadosOperFinanceiros", "Mesma explicação sobre o efeito do câmbio no resultado financeiro."),
    ],
    "P29": [
        ("019348IPE050220250104569311-65:1", "Fato relevante de divulgação das projeções de 2025, com definições e custo de capital."),
        ("019348IPE040220260134255487-62:1", "Fato relevante de divulgação das projeções de 2026, com custo de capital considerado."),
        ("019348IPE050820250182987696-31:1", "Fato relevante de revisão das projeções de 2025."),
        ("019348IPE041120250133820809-43:1", "Fato relevante de revisão das projeções de 2025."),
    ],
    "P34": [
        ("161569:v8:AtividadesEmissor/OutrasInfoRelevantes", "Descreve o acordo preliminar com o grupo de titulares das notas emitidas no exterior (41,13% das Notes)."),
        ("148162:v15:AtividadesEmissor/OutrasInfoRelevantes", "Mesma descrição do acordo com os titulares das notas no exterior."),
        ("157765:v10:AtividadesEmissor/OutrasInfoRelevantes", "Mesma descrição do acordo com os titulares das notas no exterior."),
        ("157765:v10:ComentariosDiretores/CondicoesFinanceirasPatrimoniais", "Descreve a reestruturação das notas e a emissão dos novos títulos aos bondholders."),
    ],
    "P36": [
        ("parecer:8833", "Comitê de auditoria de 2023 relata que os auditores se abstiveram de opinar por incerteza sobre a continuidade."),
        ("148162:v15:ComentariosDiretores/MudancasPraticasContabeis", "Diretoria lista a incerteza significativa sobre continuidade operacional no relatório do auditor de 2023."),
    ],
    "P38": [
        ("161761:v6:AtividadesEmissor/HistoricoEmissor", "Define a Neoenergia como holding de distribuição, transmissão, geração e comercialização."),
        ("015539IPE010920250180664484-07:1", "Apresentação aos investidores lista os segmentos: distribuição, transmissão, geração e clientes."),
        ("015539IPE180320250104573411-26:1", "Apresentação aos investidores lista os mesmos segmentos."),
    ],
    "P41": [
        ("009512IPE030820230104514112-79:1", "Cita a política de remuneração: distribuir 45% do fluxo de caixa livre quando a dívida está no limite."),
        ("009512IPE091120230104523912-87:1", "Mesma regra da política de remuneração aos acionistas."),
        ("009512IPE050320260157667456-10:1", "Mesma regra da política de remuneração aos acionistas."),
        ("009512IPE061120250161749731-28:1", "Mesma regra, com o limite de endividamento de US$ 75 bilhões."),
    ],
    "P43": [
        ("161861:v6:AtividadesEmissor/AtividadesEmissorControladas", "Descreve a incorporação da SulAmérica em dezembro de 2022 e a lógica da integração."),
        ("156981:v11:AtividadesEmissor/AtividadesEmissorControladas", "Mesma seção de outro ano, sobre a integração com a SulAmérica."),
    ],
    "P49": [
        ("135834:v7:ControleGrupoEconomico/OutrasInfRelev", "Descreve o leilão de 2020, o contrato de 2021 e a aquisição da Garliava, com a parcela da Oi Móvel, em 2022."),
        ("162599:v3:ControleGrupoEconomico/OutrasInfRelev", "Mesma descrição da compra dos ativos móveis da Oi."),
        ("017671IPE070320220104462711-22:1", "Apresentação com os detalhes da operação: valor, espectro, clientes e etapas."),
        ("017671IPE240220210104425012-58:1", "Apresentação com as etapas da aquisição e os ganhos esperados."),
    ],
    "P51": [
        ("157932:v14:AtividadesEmissor/EfeitosRegulacaoEstatal", "Relata a assinatura do Termo Único de Autorização, que concluiu a adaptação da concessão do STFC para autorização."),
        ("147290:v7:AtividadesEmissor/EfeitosRegulacaoEstatal", "Descreve o acordo para adaptação dos contratos de concessão do STFC."),
        ("135834:v7:FatoresRisco/DescricaoFatoresRisco", "Explica que a lei permite migrar da concessão, com reversão de bens, para a autorização."),
    ],
}


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)).lower()


def atende(doc: dict, criterio: dict) -> bool:
    if doc["fonte"] != criterio["fonte"]:
        return False
    titulo = doc["titulo"]
    if criterio["fonte"] == "IPE":
        if criterio.get("desde") and doc["dt_referencia"] < criterio["desde"]:
            return False
        if any(re.search(rf"\b{re.escape(p)}\b", titulo) for p in criterio["palavras"]):
            return True
        return any(_sem_acento(t) in _sem_acento(titulo) for t in criterio["titulo_contem"])
    if criterio["fonte"] == "FRE":
        return any(titulo.endswith("/ " + s) for s in criterio["secoes"])
    return (
        any(titulo.startswith(t + " (") for t in criterio["tipos"])
        and f"(DFP de {criterio['exercicio']}-12-31)" in titulo
    )


def descrever(criterio: dict) -> str:
    if criterio["fonte"] == "IPE":
        opcoes = [f"“{t}”" for t in criterio["titulo_contem"]] + [f"a palavra “{p}”" for p in dict.fromkeys(criterio["palavras"])]
        base = "fatos e comunicados com " + " ou ".join(opcoes) + " no título"
        return base + (f", a partir de {criterio['desde']}" if criterio.get("desde") else "")
    if criterio["fonte"] == "FRE":
        return "Formulário de Referência, seção " + " ou ".join(f"“{s}”" for s in criterio["secoes"]) + " (qualquer ano)"
    return " ou ".join(f"“{t}”" for t in criterio["tipos"]) + f" da DFP de {criterio['exercicio']}"


def main() -> int:
    with open(CATALOGO, encoding="utf-8", newline="") as arquivo:
        catalogo = list(csv.DictReader(arquivo, delimiter=";"))

    conjunto, falhas = [], []
    linhas_md = [
        "# Conjunto de perguntas de referência do piloto",
        "",
        "Perguntas usadas para medir a busca nos documentos. Cada uma indica quais documentos a respondem;",
        "a busca acerta quando ao menos um deles aparece entre os primeiros resultados.",
        "",
        "| Nº | Companhia | Tipo | Pergunta | Considera correto | Documentos |",
        "|---|---|---|---|---|---|",
    ]
    numero = 0
    for prefixo, perguntas in PERGUNTAS:
        docs_cia = [d for d in catalogo if d["companhia"].startswith(prefixo)]
        if not docs_cia:
            falhas.append(f"companhia não encontrada: {prefixo}")
            continue
        companhia, cd_cvm = docs_cia[0]["companhia"], int(docs_cia[0]["cd_cvm"])
        for tipo, pergunta, criterio in perguntas:
            numero += 1
            relevantes = sorted({d["chave_origem"] for d in docs_cia if atende(d, criterio)})
            if not relevantes:
                falhas.append(f"P{numero:02d} sem documentos: {pergunta}")
            exemplos = sorted({f"{d['dt_referencia']} {d['titulo'][:70]}" for d in docs_cia if d["chave_origem"] in relevantes})
            identificador = f"P{numero:02d}"
            chaves_cia = {d["chave_origem"] for d in docs_cia}
            acrescimos = []
            for chave, justificativa in ACRESCIMOS.get(identificador, []):
                if chave not in chaves_cia:
                    falhas.append(f"{identificador}: acréscimo fora do catálogo da companhia: {chave}")
                elif chave not in relevantes:
                    acrescimos.append({"chave": chave, "justificativa": justificativa})
            conjunto.append({
                "id": identificador, "companhia": companhia, "cd_cvm": cd_cvm, "tipo": tipo,
                "pergunta": pergunta, "criterio": descrever(criterio), "relevantes": relevantes,
                **({"acrescimos": acrescimos} if acrescimos else {}),
            })
            linhas_md.append(
                f"| {identificador} | {companhia} | {tipo} | {pergunta} | {descrever(criterio)} | "
                f"{len(relevantes)}{f' + {len(acrescimos)} revisados' if acrescimos else ''} |"
            )
            print(f"P{numero:02d} {len(relevantes):3d}  {pergunta[:70]}")
            for exemplo in exemplos[:3]:
                print(f"          {exemplo}")

    if falhas:
        print("\n".join(["", "Falhas:"] + falhas))
        return 1
    revisados = [p for p in conjunto if p.get("acrescimos")]
    linhas_md += ["", "## Acréscimos revisados", "",
                  "Documentos de outro tipo que também respondem à pergunta, identificados lendo os 5 primeiros",
                  "resultados da busca híbrida nas perguntas em que ela errou. Só entra o trecho que responde",
                  "por si só. Como a revisão olhou apenas os resultados da busca híbrida, os acréscimos favorecem",
                  "essa busca na comparação com as outras.", ""]
    for p in revisados:
        linhas_md.append(f"**{p['id']}** — {p['pergunta']}")
        linhas_md += [f"- `{a['chave']}`: {a['justificativa']}" for a in p["acrescimos"]]
        linhas_md.append("")
    SAIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps({"versao": 1, "perguntas": conjunto}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    SAIDA_MD.write_text("\n".join(linhas_md) + "\n", encoding="utf-8")
    print(f"\n{len(conjunto)} perguntas gravadas em {SAIDA_JSON} e {SAIDA_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
