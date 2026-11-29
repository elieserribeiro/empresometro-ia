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
            conjunto.append({
                "id": f"P{numero:02d}", "companhia": companhia, "cd_cvm": cd_cvm, "tipo": tipo,
                "pergunta": pergunta, "criterio": descrever(criterio), "relevantes": relevantes,
            })
            linhas_md.append(
                f"| P{numero:02d} | {companhia} | {tipo} | {pergunta} | {descrever(criterio)} | {len(relevantes)} |"
            )
            print(f"P{numero:02d} {len(relevantes):3d}  {pergunta[:70]}")
            for exemplo in exemplos[:3]:
                print(f"          {exemplo}")

    if falhas:
        print("\n".join(["", "Falhas:"] + falhas))
        return 1
    SAIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps({"versao": 1, "perguntas": conjunto}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    SAIDA_MD.write_text("\n".join(linhas_md) + "\n", encoding="utf-8")
    print(f"\n{len(conjunto)} perguntas gravadas em {SAIDA_JSON} e {SAIDA_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
