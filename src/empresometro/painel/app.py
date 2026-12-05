"""Painel do Empresômetro IA.

    streamlit run src/empresometro/painel/app.py

A resposta da API preenche os sete espaços do painel: 1 contexto, 2 indicadores, 3 gráficos, 4 tabelas,
5 análise e pontos de atenção, 6 fontes, 7 aprofundar. A coluna da direita traz a explicação dos conceitos e a conversa da sessão; as
perguntas anteriores seguem para a API, para que perguntas de continuação ("e a dívida dela?") funcionem.
"""

from __future__ import annotations

import uuid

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


@st.cache_data(ttl=300, show_spinner=False)
def rastreamento_externo() -> bool:
    """A API informa se as perguntas também são enviadas ao Langfuse; o aviso do painel muda conforme isso."""
    return bool((cliente.situacao() or {}).get("rastreamento_externo"))


@st.cache_data(ttl=300, show_spinner=False)
def administracao_ligada() -> bool:
    """A API informa se há senha definida para a área administrativa; sem ela, o atalho não aparece."""
    return bool((cliente.situacao() or {}).get("administracao"))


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
         'O Empresômetro IA não faz recomendações de investimento. As perguntas e as respostas são registradas '
         'para avaliar e melhorar o serviço'
         + (", inclusive em um serviço externo de observabilidade (Langfuse)" if rastreamento_externo() else "")
         + ".</p>")


def botoes(perguntas: list[str], prefixo: str, colunas: int = 1) -> None:
    grade = st.columns(colunas) if colunas > 1 else [st.container()]
    for n, pergunta in enumerate(perguntas):
        with grade[n % len(grade)]:
            st.button(pergunta, key=f"{prefixo}-{n}", on_click=enviar, args=(pergunta,), width="stretch")


def desenhar(resposta: dict, feitas: list[str] | None = None) -> None:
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
    # As sugestões já perguntadas nesta conversa saem, e as seguintes da lista entram no lugar.
    sugestoes = componentes.sugestoes_novas(resposta.get("sugestoes", []), feitas or [])
    if sugestoes:
        html(componentes.rotulo(next(numero), "Aprofundar"))
        botoes(sugestoes, "sugestao")      # uma por linha: os nomes das companhias são longos


@st.cache_data(ttl=3600, show_spinner=False)
def glossario() -> list[dict]:
    return cliente.conceitos()


@st.dialog("Entenda os conceitos", width="large")
def janela_de_conceitos(resposta: dict | None) -> None:
    """Caixa de diálogo com a explicação, em linguagem simples, dos conceitos usados no painel."""
    conceitos = glossario()
    if not conceitos:
        glossario.clear()                     # não guarda a falha: tenta de novo na próxima abertura
        st.info("Não foi possível carregar as explicações agora. Tente de novo em instantes.")
        return
    presentes, demais = componentes.conceitos_da_resposta(conceitos, resposta) if resposta else ([], conceitos)
    if presentes:
        html('<span class="emp-rotulo">Nesta resposta</span>' + "".join(componentes.conceito(c) for c in presentes))
    grupos = list(dict.fromkeys(c["grupo"] for c in demais))
    if demais:
        html(f'<span class="emp-rotulo" style="margin-top:14px">{"Outros conceitos" if presentes else "Conceitos"}</span>')
    for grupo in grupos:
        with st.expander(grupo):
            html("".join(componentes.conceito(c) for c in demais if c["grupo"] == grupo))


def coluna_lateral(resposta: dict | None) -> None:
    """À direita: o botão dos conceitos e o histórico da conversa."""
    historico = st.session_state.get("historico", [])
    if st.button("Entenda os conceitos", key="conceitos", width="stretch",
                 help="Explica, em linguagem simples, receita líquida, lucro líquido, ROE e os demais termos."):
        janela_de_conceitos(resposta)
    html('<span class="emp-rotulo" style="margin-top:10px">Conversa</span>')
    if not historico:
        st.caption("As perguntas desta sessão aparecem aqui. Clique em uma para rever a resposta.")
        return
    for n in range(len(historico) - 1, -1, -1):          # a mais recente em cima
        item = historico[n]
        marca = "● " if n == st.session_state.get("atual") else ""
        st.button(marca + item["pergunta"], key=f"historico-{n}", width="stretch",
                  on_click=lambda i=n: st.session_state.update(atual=i, erro=None),
                  help=item["resposta"].get("titulo"))
    if st.button("Nova conversa", key="nova", width="stretch"):
        for chave in ("historico", "atual", "erro", "pendente", "sessao"):
            st.session_state.pop(chave, None)
        st.rerun()
    st.caption("O histórico vale para esta sessão do navegador e some ao fechar a página.")


def consultar(pergunta: str) -> None:
    historico = st.session_state.setdefault("historico", [])
    # Só respostas úteis servem de contexto: as recusadas e as sem título não ajudam o supervisor.
    anteriores = [{"pergunta": h["pergunta"], "titulo": h["resposta"].get("titulo", "")}
                  for h in historico if not h["resposta"].get("bloqueada")]
    # Um identificador por conversa: "Nova conversa" apaga este e a próxima pergunta cria outro.
    sessao = st.session_state.setdefault("sessao", uuid.uuid4().hex)
    try:
        resposta = cliente.perguntar(pergunta, anteriores[-cliente.MAXIMO_DE_ANTERIORES:], sessao=sessao)
    except cliente.ApiIndisponivel as erro:
        st.session_state["erro"] = str(erro)
        return
    historico.append({"pergunta": pergunta, "resposta": resposta})
    del historico[:-MAXIMO_NO_HISTORICO]
    st.session_state.update(atual=len(historico) - 1, erro=None)


def principal() -> None:
    st.set_page_config(page_title="Empresômetro IA", layout="wide", initial_sidebar_state="collapsed")
    componentes.sem_traducao()
    html(componentes.ESTILO + componentes.TOPO)
    with st.container(key="caixa"):
        caixa_de_pergunta()
    pendente = st.session_state.pop("pendente", None)
    if pendente:
        with st.spinner(f"Consultando os dados para: {pendente}"):
            consultar(pendente)
    historico, atual = st.session_state.get("historico", []), st.session_state.get("atual")
    resposta = historico[atual]["resposta"] if historico and atual is not None and atual < len(historico) else None
    painel, lateral = st.columns([3.4, 1], gap="medium")
    with lateral, st.container(key="lateral"):
        coluna_lateral(resposta)
    with painel:
        if st.session_state.get("erro"):
            st.error(st.session_state["erro"])
        if resposta:
            desenhar(resposta, feitas=[h["pergunta"] for h in historico])
        elif not st.session_state.get("erro"):
            html('<span class="emp-rotulo">Experimente uma destas perguntas</span>')
            botoes(EXEMPLOS, "exemplo", colunas=2)
    if administracao_ligada():
        # Só aparece quando há senha definida para a área administrativa.
        componentes.ligacao("pages/administracao.py", "Administração", "/administracao")


principal()
