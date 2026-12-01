"""Painel do Empresômetro IA.

    streamlit run src/empresometro/painel/app.py

A resposta da API preenche os sete espaços do painel: 1 contexto, 2 indicadores, 3 gráficos, 4 tabelas,
5 análise e pontos de atenção, 6 fontes, 7 aprofundar. A barra lateral guarda a conversa da sessão; as
perguntas anteriores seguem para a API, para que perguntas de continuação ("e a dívida dela?") funcionem.
"""

from __future__ import annotations

import streamlit as st

from empresometro.painel import cliente, componentes

MAXIMO_NO_HISTORICO = 30
EXEMPLOS = [
    "Como está a saúde financeira da Petrobras?",
    "Compare a rentabilidade da Gerdau e da Embraer",
    "Quais empresas de energia elétrica têm o maior ROE?",
    "Como a alta da Selic afetou as empresas de energia elétrica?",
]


def html(conteudo: str) -> None:
    st.markdown(conteudo, unsafe_allow_html=True)


def enviar(pergunta: str) -> None:
    """Guarda a pergunta; a consulta acontece na próxima passada do script, já com o aviso de espera na tela."""
    pergunta = " ".join((pergunta or "").split())
    if pergunta:
        st.session_state["pendente"] = pergunta


def caixa_de_pergunta() -> None:
    """Caixa grande, logo abaixo do título, como nos assistentes de conversa."""
    with st.form("pergunta", clear_on_submit=True, border=False):
        campo, botao = st.columns([7, 1], gap="small", vertical_alignment="bottom")
        with campo:
            texto = st.text_input("Sua pergunta", max_chars=500, label_visibility="collapsed",
                                  placeholder="Pergunte sobre uma empresa, um setor ou um indicador")
        with botao:
            enviado = st.form_submit_button("Perguntar", type="primary", width="stretch")
        if enviado:
            enviar(texto)
    html('<p class="emp-rodape">As respostas usam dados públicos da CVM, do Banco Central e do IBGE. '
         'O Empresômetro IA não faz recomendações de investimento.</p>')


def botoes(perguntas: list[str], prefixo: str, colunas: int = 1) -> None:
    grade = st.columns(colunas) if colunas > 1 else [st.container()]
    for n, pergunta in enumerate(perguntas):
        with grade[n % len(grade)]:
            st.button(pergunta, key=f"{prefixo}-{n}", on_click=enviar, args=(pergunta,), width="stretch")


def desenhar(resposta: dict) -> None:
    """Os espaços, numerados na ordem em que aparecem. Em pergunta sobre documentos, a análise e as
    fontes vêm antes dos números."""
    numero = iter(range(1, 8))

    def numeros() -> None:
        if resposta.get("indicadores"):
            html(componentes.rotulo(next(numero), "Indicadores-chave") + componentes.indicadores(resposta["indicadores"]))
        graficos = [g for g in resposta.get("graficos", [])
                    if any(p.get("valor") is not None for p in g.get("pontos", []))]
        if graficos:
            html(componentes.rotulo(next(numero), "Gráficos"))
            largos = [g for g in graficos if any(len(str(p["rotulo"])) > 12 for p in g["pontos"])]
            colunas = st.columns(1 if largos or len(graficos) == 1 else 2)
            for n, grafico in enumerate(graficos):
                with colunas[n % len(colunas)]:
                    st.plotly_chart(componentes.figura(grafico), width="stretch",
                                    config={"displayModeBar": False}, key=f"grafico-{n}")
        if resposta.get("tabelas"):
            html(componentes.rotulo(next(numero), "Tabela analítica") + "".join(
                f'<div class="emp-cartao">{componentes.tabela(t)}</div>' for t in resposta["tabelas"]))

    def texto() -> None:
        if resposta.get("analise") or resposta.get("alertas"):
            html(componentes.rotulo(next(numero), "Análise e pontos de atenção")
                 + componentes.analise(resposta.get("analise", ""), resposta.get("alertas", [])))
        if resposta.get("fontes"):
            html(componentes.rotulo(next(numero), "Evidências e fontes") + componentes.fontes(resposta["fontes"]))

    html(componentes.rotulo(next(numero), "Pergunta e contexto") + componentes.contexto(resposta))
    html(componentes.conferencia(resposta))
    for parte in ((texto, numeros) if resposta.get("tipo") == "documental" else (numeros, texto)):
        parte()
    if resposta.get("sugestoes"):
        html(componentes.rotulo(next(numero), "Aprofundar"))
        botoes(resposta["sugestoes"], "sugestao", colunas=min(3, len(resposta["sugestoes"])))


def barra_lateral() -> None:
    """Histórico da conversa: cada pergunta da sessão traz de volta o painel da sua resposta."""
    historico = st.session_state.get("historico", [])
    with st.sidebar:
        html('<span class="emp-rotulo">Conversa</span>')
        if st.button("Nova conversa", key="nova", width="stretch", type="primary", disabled=not historico):
            for chave in ("historico", "atual", "erro", "pendente"):
                st.session_state.pop(chave, None)
            st.rerun()
        if not historico:
            st.caption("As perguntas desta sessão aparecem aqui. Clique em uma para rever a resposta.")
        for n in range(len(historico) - 1, -1, -1):          # a mais recente em cima
            item = historico[n]
            marca = "● " if n == st.session_state.get("atual") else ""
            st.button(marca + item["pergunta"], key=f"historico-{n}", width="stretch",
                      on_click=lambda i=n: st.session_state.update(atual=i, erro=None),
                      help=item["resposta"].get("titulo"))
        if historico:
            st.caption("O histórico vale para esta sessão do navegador e some ao fechar a página.")


def consultar(pergunta: str) -> None:
    historico = st.session_state.setdefault("historico", [])
    # Só respostas úteis servem de contexto: as recusadas e as sem título não ajudam o supervisor.
    anteriores = [{"pergunta": h["pergunta"], "titulo": h["resposta"].get("titulo", "")}
                  for h in historico if not h["resposta"].get("bloqueada")]
    try:
        resposta = cliente.perguntar(pergunta, anteriores[-cliente.MAXIMO_DE_ANTERIORES:])
    except cliente.ApiIndisponivel as erro:
        st.session_state["erro"] = str(erro)
        return
    historico.append({"pergunta": pergunta, "resposta": resposta})
    del historico[:-MAXIMO_NO_HISTORICO]
    st.session_state.update(atual=len(historico) - 1, erro=None)


def principal() -> None:
    st.set_page_config(page_title="Empresômetro IA", layout="wide", initial_sidebar_state="auto")
    html(componentes.ESTILO + componentes.TOPO)
    with st.container(key="caixa"):
        caixa_de_pergunta()
    pendente = st.session_state.pop("pendente", None)
    if pendente:
        with st.spinner(f"Consultando os dados para: {pendente}"):
            consultar(pendente)
    barra_lateral()
    historico, atual = st.session_state.get("historico", []), st.session_state.get("atual")
    if st.session_state.get("erro"):
        st.error(st.session_state["erro"])
    if historico and atual is not None and atual < len(historico):
        desenhar(historico[atual]["resposta"])
    elif not st.session_state.get("erro"):
        html('<span class="emp-rotulo">Experimente uma destas perguntas</span>')
        botoes(EXEMPLOS, "exemplo", colunas=2)


principal()
