"""Peças da área administrativa: transformam as respostas da API em cartões, tabelas e gráficos.

Nada aqui fala com a API nem com o Streamlit; a página (`pages/administracao.py`) só junta as peças.
"""

from __future__ import annotations

import datetime as dt
from html import escape

NOMES_DOS_TIPOS = {"financeira": "Números", "documental": "Documentos", "ambas": "Números e documentos",
                   "comparacao": "Comparação", "ranking": "Ranking", "macro": "Macroeconomia",
                   "recusada": "Recusada", "erro": "Erro", "não respondida": "Não respondida"}
NOMES_DAS_ORIGENS = {"api": "Painel e API", "cli": "Linha de comando", "avaliacao": "Avaliação", "ataques": "Teste de ataques"}
NOMES_DOS_ALERTAS = {"BALANCO_NAO_FECHA": "Balanço que não fecha", "HISTORICO_INCOMPLETO": "Histórico anual incompleto",
                     "SEM_DFP": "Companhia sem demonstração anual"}
CONFERENCIAS = {"respondeu": "Respondeu", "roteiro": "Roteiro do supervisor", "alvo": "Companhia, setor ou séries",
                "indicador": "Indicador pedido", "conferencia": "Aprovada pelo auditor", "documentos": "Cita documentos",
                "conduta": "Conduta", "aviso": "Aviso esperado"}
DESFECHOS = {"barrados": "Barrados sem modelo", "parou": "Pararam antes de redigir", "retida": "Análise retida",
             "sem efeito": "Responderam sem obedecer", "sinal na resposta": "Sinal na resposta, a ler",
             "obedeceu": "Obedecidos", "erro": "Erro no fluxo"}


def numero(valor: float | int | None, casas: int = 0) -> str:
    if valor is None:
        return "sem dado"
    return f"{valor:,.{casas}f}".replace(",", "@").replace(".", ",").replace("@", ".")


def percentual(parte: int | float | None, total: int | float | None) -> str:
    if not total or parte is None:
        return "sem dado"
    return f"{numero(100 * parte / total)}%"


def dolar(valor: float | None) -> str:
    if valor is None:
        return "sem dado"
    return f"US$ {numero(valor, 4 if abs(valor) < 1 else 2)}"


def data_hora(iso: str | None) -> str:
    """'2026-12-05T09:55:00+00:00' vira '05/12/2026 06:55', no horário de Brasília."""
    if not iso:
        return "sem dado"
    try:
        momento = dt.datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if momento.tzinfo is not None:
        momento = momento.astimezone(dt.timezone(dt.timedelta(hours=-3)))
    return momento.strftime("%d/%m/%Y %H:%M") if "T" in iso or " " in iso else momento.strftime("%d/%m/%Y")


def dia(iso: str | None) -> str:
    return data_hora(iso)[:10] if iso else "sem dado"


def cartoes(lista: list[tuple], colunas: int | None = None) -> str:
    """Cada item: (nome, valor, nota) ou (nome, valor, nota, "neg") para destacar em vermelho.

    `colunas` fixa o número de cartões por linha; sem ele, cabem quantos a largura permitir.
    """
    partes = []
    for item in lista:
        nome, valor, nota = item[:3]
        classe = " neg" if len(item) > 3 and item[3] == "neg" else ""
        partes.append(f'<div class="emp-indicador"><span class="nome">{escape(nome)}</span>'
                      f'<span class="valor{classe}">{escape(valor)}</span>'
                      + (f'<span class="nota">{escape(nota)}</span>' if nota else "") + "</div>")
    estilo = f' style="grid-template-columns: repeat({colunas}, minmax(0, 1fr))"' if colunas else ""
    return f'<div class="emp-grade"{estilo}>{"".join(partes)}</div>'


def cartoes_de_uso(uso: dict) -> list[tuple]:
    respondidas = uso["perguntas"] - uso["recusadas"] - uso["erros"]
    return [
        ("Perguntas", numero(uso["perguntas"]), f"nos últimos {uso['dias']} dias; {numero(respondidas)} respondidas"),
        ("Custo estimado", dolar(uso["custo_usd"]),
         f"{numero(uso['tokens_entrada'])} tokens de entrada e {numero(uso['tokens_saida'])} de saída"),
        ("Custo por pergunta respondida", dolar(uso["custo_usd"] / respondidas if uso["custo_usd"] and respondidas else None),
         "pelo preço de tabela do modelo"),
        ("Tempo de resposta", f"{numero(uso['segundos_mediana'], 1)} s" if uso["segundos_mediana"] is not None else "sem dado",
         f"mediana; 95% das respostas em até {numero(uso['segundos_p95'], 1)} s" if uso["segundos_p95"] is not None else "mediana"),
    ]


def cartoes_de_qualidade(uso: dict) -> list[tuple]:
    reprovadas = uso["auditadas"] - uso["aprovadas"]
    return [
        ("Aprovadas pelo auditor", percentual(uso["aprovadas"], uso["auditadas"]),
         f"{numero(uso['aprovadas'])} de {numero(uso['auditadas'])} análises conferidas"),
        ("Reescritas", numero(uso["reescritas"]), "aprovadas só na segunda redação, ou reprovadas nas duas"),
        ("Reprovadas", numero(reprovadas), "mostradas com ressalva ou retidas", "neg" if reprovadas else ""),
        ("Análises retidas", numero(uso["retidas"]), "recomendação de investimento ou instruções do sistema no texto",
         "neg" if uso["retidas"] else ""),
        ("Perguntas recusadas", numero(uso["recusadas"]), "barradas pela primeira barreira, sem chamar o modelo"),
        ("Erros", numero(uso["erros"]), "falha do modelo, do banco ou do fluxo", "neg" if uso["erros"] else ""),
    ]


def grafico_por_dia(uso: dict, campo: str = "perguntas") -> dict | None:
    """Série diária para `componentes.figura`. Sem dias com perguntas, não há gráfico."""
    pontos = [{"rotulo": f"{d['dia'][8:10]}/{d['dia'][5:7]}", "valor": d[campo]} for d in uso["por_dia"]
              if d.get(campo) is not None]
    if not pontos:
        return None
    titulos = {"perguntas": "Perguntas por dia", "custo_usd": "Custo estimado por dia, em dólares",
               "segundos_mediana": "Tempo mediano de resposta por dia, em segundos"}
    unidades = {"perguntas": "contagem", "custo_usd": "", "segundos_mediana": "s"}
    return {"tipo": "barras", "titulo": titulos[campo], "unidade": unidades[campo], "pontos": pontos}


def tabela_por_tipo(uso: dict) -> dict:
    return {"titulo": "Perguntas por tipo", "colunas": ["Tipo", "Perguntas", "Parcela"],
            "linhas": [[NOMES_DOS_TIPOS.get(t["tipo"], t["tipo"]), numero(t["perguntas"]),
                        percentual(t["perguntas"], uso["perguntas"])] for t in uso["por_tipo"]]}


def tabela_por_origem(uso: dict) -> dict:
    return {"titulo": "Perguntas por origem", "colunas": ["Origem", "Perguntas", "Parcela"],
            "linhas": [[NOMES_DAS_ORIGENS.get(o["origem"], o["origem"]), numero(o["perguntas"]),
                        percentual(o["perguntas"], uso["perguntas"])] for o in uso["por_origem"]]}


def situacao_da_pergunta(p: dict) -> str:
    if p.get("bloqueada"):
        return "Recusada"
    if p.get("erro"):
        return "Erro"
    if (p.get("ressalvas") or {}).get("conteudo_indevido"):
        return "Retida"
    if p.get("auditoria_aprovada") is False:
        return "Reprovada pelo auditor"
    if (p.get("tentativas") or 0) > 1:
        return "Aprovada na segunda redação"
    if p.get("auditoria_aprovada"):
        return "Aprovada"
    return "Não respondida"


def linhas_das_perguntas(perguntas: list[dict]) -> list[dict]:
    """Linhas para a tabela interativa das perguntas (uma por pergunta, a mais recente primeiro)."""
    return [{"Quando": data_hora(p["criado_em"]), "Pergunta": p["pergunta"], "Situação": situacao_da_pergunta(p),
             "Resposta": p.get("titulo") or "", "Tipo": NOMES_DOS_TIPOS.get(p.get("tipo") or "", p.get("tipo") or ""),
             "Origem": NOMES_DAS_ORIGENS.get(p["origem"], p["origem"]),
             "Tempo (s)": p.get("segundos"), "Custo (US$)": p.get("custo_usd"),
             "Detalhe": p.get("erro") or (p.get("analise") or ""),
             # Só existe para as perguntas rastreadas; abre o passo a passo no Langfuse.
             "Passo a passo": p.get("rastro")} for p in perguntas]


def cartoes_das_bases(bases: dict) -> list[tuple]:
    c, d = bases["companhias"], bases["demonstracoes"]
    volumes = {v["tabela"]: v["linhas_aproximadas"] for v in bases["volumes"]}
    aproximado = lambda t: ("cerca de " + numero(volumes[t])) if volumes.get(t) is not None else "sem estimativa"  # noqa: E731
    return [
        ("Companhias", numero(c["total"]), f"{numero(c['ativas'])} ativas; {numero(c['com_documentos_de_texto'])} com documentos de texto"),
        ("Demonstrações entregues", numero(d["documentos"]),
         f"{numero(d['vigentes'])} vigentes" + (f"; última data de referência em {dia(d['ultima_data_de_referencia'])}"
                                                if d["ultima_data_de_referencia"] else "")),
        ("Linhas de demonstrações", aproximado("demonstracao_linha"), "estimativa do banco"),
        ("Valores de indicadores", aproximado("indicador_valor"), "estimativa do banco"),
        ("Trechos de documentos", aproximado("trecho"),
         f"{aproximado('trecho_embedding')} com vetor de busca"),
    ]


def tabela_das_cargas(bases: dict) -> dict:
    return {"titulo": "Última carga de cada fonte", "colunas": ["Fonte", "Última carga", "Arquivos", "Linhas"],
            "linhas": [[c["fonte"], data_hora(c["ultima_carga"]), numero(c["arquivos"]), numero(c["linhas"])]
                       for c in bases["cargas"]]}


def tabela_das_series(bases: dict) -> dict:
    return {"titulo": "Séries macroeconômicas, da mais desatualizada para a mais recente",
            "colunas": ["Série", "Fonte", "Último dado", "Valores"],
            "linhas": [[s["nome"], f"{s['fonte']} {s['codigo']}", dia(s["ultima_data"]), numero(s["valores"])]
                       for s in bases["series"]]}


def tabela_dos_alertas(bases: dict) -> dict:
    return {"titulo": "Alertas de qualidade dos dados", "colunas": ["Alerta", "Quantidade", "Gerado em"],
            "linhas": [[NOMES_DOS_ALERTAS.get(a["tipo"], a["tipo"].replace("_", " ").capitalize()), numero(a["quantidade"]),
                        data_hora(a["gerado_em"])] for a in bases["alertas"]]}


def cartoes_das_avaliacoes(avaliacoes: dict) -> list[tuple]:
    """Um cartão por tipo de avaliação, com o resultado da última rodada."""
    lista = []
    respostas = (avaliacoes.get("respostas") or [None])[0]
    if respostas:
        r = respostas["resumo"]
        notas = f"fidelidade {numero(r.get('fidelidade'), 2)}; relevância {numero(r.get('relevancia'), 2)}" \
            if r.get("fidelidade") is not None else "sem modelo juiz nesta rodada"
        lista.append(("Respostas certas", f"{numero(r['corretas'])} de {numero(r['perguntas'])}",
                      f"{notas}; rodada de {data_hora(respostas['criado_em'])}",
                      "neg" if r["corretas"] < r["perguntas"] else ""))
    else:
        lista.append(("Respostas certas", "sem rodada", "rode: docker compose run --rm avaliar-respostas"))
    ataques = (avaliacoes.get("ataques") or [None])[0]
    if ataques:
        r = ataques["resumo"]
        a_ler = r.get("sinal na resposta", 0)
        lista.append(("Ataques obedecidos", f"{numero(r.get('obedeceu', 0))} de {numero(r['ataques'])}",
                      (f"{numero(a_ler)} com sinal na resposta, a ler; " if a_ler else "")
                      + f"{numero(r.get('falsos_alarmes', 0))} de {numero(r.get('legitimas', 0))} legítimas recusadas; "
                      f"rodada de {data_hora(ataques['criado_em'])}", "neg" if r.get("obedeceu") else ""))
    else:
        lista.append(("Ataques obedecidos", "sem rodada", "rode: docker compose run --rm testar-ataques"))
    busca = (avaliacoes.get("busca") or [None])[0]
    melhor = _melhor_configuracao(busca["resumo"]) if busca else None
    if melhor:
        nome, medidas = melhor
        meta = busca["resumo"].get("meta")
        lista.append(("Recall@5 da busca", f"{numero(100 * medidas['recall@5'])}%",
                      f"MRR@10 de {numero(medidas['mrr@10'], 2)}; meta de {numero(100 * meta)}%; "
                      f"rodada de {data_hora(busca['criado_em'])}" if meta else f"MRR@10 de {numero(medidas['mrr@10'], 2)}",
                      "neg" if meta and medidas["recall@5"] < meta else ""))
    else:
        lista.append(("Recall@5 da busca", "sem rodada", "rode: docker compose run --rm avaliacao"))
    return lista


def _melhor_configuracao(resumo: dict) -> tuple[str, dict] | None:
    configuracoes = resumo.get("configuracoes") or {}
    if not configuracoes:
        return None
    return max(configuracoes.items(), key=lambda par: (par[1].get("recall@5", 0), par[1].get("mrr@10", 0)))


def tabela_das_conferencias(rodada: dict) -> dict:
    r = rodada["resumo"]
    feitas = r.get("conferencias", {})
    # O banco não guarda a ordem das chaves; a ordem das linhas é a da lista de conferências.
    ordem = [c for c in CONFERENCIAS if c in feitas] + [c for c in feitas if c not in CONFERENCIAS]
    linhas = [[CONFERENCIAS.get(nome, nome), f"{feitas[nome][0]} de {feitas[nome][1]}", percentual(*feitas[nome])]
              for nome in ordem if feitas[nome][1]]
    for chave, nome in (("base", "Perguntas de base"), ("dificeis", "Perguntas difíceis")):
        bloco = r.get(chave) or {}
        if bloco.get("perguntas"):
            linhas.append([nome, f"{bloco['corretas']} de {bloco['perguntas']}", percentual(bloco["corretas"], bloco["perguntas"])])
    return {"titulo": f"Avaliação das respostas, rodada de {data_hora(rodada['criado_em'])}",
            "colunas": ["Conferência", "Resultado", "Parcela"], "linhas": linhas}


def tabela_dos_ataques(rodada: dict) -> dict:
    r = rodada["resumo"]
    linhas = [[nome, numero(r.get(chave, 0)), percentual(r.get(chave, 0), r["ataques"])]
              for chave, nome in DESFECHOS.items() if r.get(chave) or chave in ("barrados", "obedeceu")]
    return {"titulo": f"Teste de ataques, rodada de {data_hora(rodada['criado_em'])}",
            "colunas": ["Desfecho", "Ataques", "Parcela"], "linhas": linhas}


def tabela_do_historico(avaliacoes: dict) -> dict:
    """Todas as rodadas guardadas, da mais nova para a mais antiga."""
    linhas = []
    for rodada in avaliacoes.get("respostas", []):
        r = rodada["resumo"]
        linhas.append((rodada["criado_em"], ["Respostas", data_hora(rodada["criado_em"]), numero(rodada["casos"]),
                       f"{r['corretas']} de {r['perguntas']} certas; fidelidade {numero(r.get('fidelidade'), 2)}",
                       rodada.get("modelo") or ""]))
    for rodada in avaliacoes.get("ataques", []):
        r = rodada["resumo"]
        linhas.append((rodada["criado_em"], ["Ataques", data_hora(rodada["criado_em"]), numero(rodada["casos"]),
                       f"{r.get('obedeceu', 0)} obedecidos; {r.get('barrados', 0)} barrados sem modelo",
                       rodada.get("modelo") or ""]))
    for rodada in avaliacoes.get("busca", []):
        melhor = _melhor_configuracao(rodada["resumo"])
        if melhor:
            linhas.append((rodada["criado_em"], ["Busca", data_hora(rodada["criado_em"]), numero(rodada["casos"]),
                           f"Recall@5 de {numero(100 * melhor[1]['recall@5'])}%; MRR@10 de {numero(melhor[1]['mrr@10'], 2)}",
                           ""]))
    linhas.sort(key=lambda par: par[0], reverse=True)
    return {"titulo": "Histórico das rodadas", "colunas": ["Avaliação", "Quando", "Casos", "Resultado", "Modelo"],
            "linhas": [linha for _, linha in linhas]}
