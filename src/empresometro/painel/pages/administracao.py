"""Área administrativa do Empresômetro IA: uso, qualidade, bases de dados e avaliações.

Abre em http://localhost:8501/administracao. Como o painel, só conversa com a API; a senha é a da
variável EMPRESOMETRO_ADMIN_SENHA e fica só na sessão do navegador.
"""

from __future__ import annotations

import streamlit as st

from empresometro.painel import administracao as adm
from empresometro.painel import cliente, componentes

PERIODOS = {"7 dias": 7, "30 dias": 30, "90 dias": 90}
FILTROS = {"Todas": "todas", "Recusadas": "recusadas", "Com erro": "erros", "Reprovadas pelo auditor": "reprovadas",
           "Reescritas": "reescritas"}


def html(conteudo: str) -> None:
    st.markdown(conteudo, unsafe_allow_html=True)


def cartao_com_tabela(dados: dict) -> None:
    if dados["linhas"]:
        html(f'<div class="emp-cartao">{componentes.tabela(dados)}</div>')


def grafico(dados: dict | None, chave: str) -> None:
    if dados:
        with st.container(border=True):
            st.plotly_chart(componentes.figura(dados), width="stretch", key=chave, config={"displayModeBar": False})


def entrada() -> str | None:
    """Pede a senha uma vez por sessão do navegador. Devolve a senha aceita, ou None."""
    if st.session_state.get("admin_senha"):
        return st.session_state["admin_senha"]
    with st.form("entrada", border=True):
        st.markdown("**Área restrita.** Informe a senha definida em `EMPRESOMETRO_ADMIN_SENHA`, no arquivo `.env`.")
        senha = st.text_input("Senha", type="password", max_chars=200)
        senha = senha.strip()
        if st.form_submit_button("Entrar", type="primary") and senha:
            try:
                cliente.administracao("uso", senha, dias=1)
            except cliente.SenhaRecusada:
                st.error("Senha incorreta.")
                st.caption("Se você copiou do arquivo .env: a senha é só o que vem depois do sinal de igual, sem "
                           "aspas. Evite espaços, acentos e os sinais $ e #, que o Docker interpreta de outro jeito. "
                           "Depois de mudar o arquivo, suba a API de novo.")
            except cliente.ApiIndisponivel as erro:
                st.error(str(erro))
            else:
                st.session_state["admin_senha"] = senha
                st.rerun()
    return None


def aba_de_uso(uso: dict) -> None:
    html(adm.cartoes(adm.cartoes_de_uso(uso)))
    if not uso["perguntas"]:
        st.info("Nenhuma pergunta registrada neste período.")
        return
    esquerda, direita = st.columns(2, gap="medium")
    with esquerda:
        grafico(adm.grafico_por_dia(uso, "perguntas"), "perguntas-por-dia")
        cartao_com_tabela(adm.tabela_por_tipo(uso))
    with direita:
        grafico(adm.grafico_por_dia(uso, "segundos_mediana"), "tempo-por-dia")
        cartao_com_tabela(adm.tabela_por_origem(uso))
    st.caption("O custo é estimado pelo preço de tabela do modelo; não é o valor faturado pelo provedor. "
               f"O registro guarda as perguntas por {uso['prazo_de_guarda_dias']} dias."
               if uso["prazo_de_guarda_dias"] else "O custo é estimado pelo preço de tabela do modelo.")


def aba_de_qualidade(uso: dict, senha: str) -> None:
    html(adm.cartoes(adm.cartoes_de_qualidade(uso), colunas=3))
    filtro = st.selectbox("Perguntas mais recentes", list(FILTROS), key="filtro")
    perguntas = cliente.administracao("perguntas", senha, limite=100, filtro=FILTROS[filtro])
    if not perguntas:
        st.info("Nenhuma pergunta neste recorte.")
        return
    st.dataframe(adm.linhas_das_perguntas(perguntas), width="stretch", hide_index=True, height=460,
                 column_config={"Pergunta": st.column_config.TextColumn(width="large"),
                                "Detalhe": st.column_config.TextColumn(width="large"),
                                "Passo a passo": st.column_config.LinkColumn(display_text="abrir no Langfuse"),
                                "Custo (US$)": st.column_config.NumberColumn(format="%.4f"),
                                "Tempo (s)": st.column_config.NumberColumn(format="%.1f")})
    st.caption("Até 100 perguntas, da mais recente para a mais antiga. “Detalhe” traz o começo da análise ou a "
               "mensagem de erro. “Passo a passo” aparece nas perguntas rastreadas no Langfuse, a partir desta versão, e pede "
               "o seu acesso ao Langfuse. As perguntas da avaliação e do teste de ataques não entram neste registro.")


def aba_das_bases(senha: str) -> None:
    bases = cliente.administracao("bases", senha)
    html(adm.cartoes(adm.cartoes_das_bases(bases)))
    esquerda, direita = st.columns(2, gap="medium")
    with esquerda:
        cartao_com_tabela(adm.tabela_das_cargas(bases))
        cartao_com_tabela(adm.tabela_dos_alertas(bases))
    with direita:
        cartao_com_tabela(adm.tabela_das_series(bases))
    if not bases["cargas"]:
        st.info("Nenhuma carga registrada neste banco.")
    st.caption("Os volumes das tabelas grandes são a estimativa que o próprio banco mantém; a contagem exata "
               "levaria vários segundos.")


def aba_das_avaliacoes(senha: str) -> None:
    avaliacoes = cliente.administracao("avaliacoes", senha, limite=10)
    html(adm.cartoes(adm.cartoes_das_avaliacoes(avaliacoes)))
    esquerda, direita = st.columns(2, gap="medium")
    with esquerda:
        if avaliacoes.get("respostas"):
            cartao_com_tabela(adm.tabela_das_conferencias(avaliacoes["respostas"][0]))
    with direita:
        if avaliacoes.get("ataques"):
            cartao_com_tabela(adm.tabela_dos_ataques(avaliacoes["ataques"][0]))
    cartao_com_tabela(adm.tabela_do_historico(avaliacoes))
    st.caption("Cada rodada completa das avaliações grava aqui o seu resumo. Os relatórios inteiros, com as "
               "perguntas e as respostas, ficam em docs/avaliacao. Ensaios com parte do conjunto não entram.")


def principal() -> None:
    st.set_page_config(page_title="Administração · Empresômetro IA", layout="wide", initial_sidebar_state="collapsed")
    componentes.sem_traducao()
    html(componentes.ESTILO + componentes.TOPO)
    titulo, voltar = st.columns([5, 1], vertical_alignment="center")
    with titulo:
        st.subheader("Administração")
    with voltar:
        componentes.ligacao("app.py", "Voltar ao painel", "/")
    situacao = cliente.situacao()
    if situacao is None:
        st.error("Não foi possível falar com a API. Ela pode estar iniciando; tente de novo em um minuto.")
        return
    if not situacao.get("administracao"):
        st.info("A área administrativa está desligada. Para ligar, defina `EMPRESOMETRO_ADMIN_SENHA` no arquivo "
                "`.env`, com ao menos 8 caracteres, e suba a API de novo.")
        return
    senha = entrada()
    if senha is None:
        return
    periodo, _, sair = st.columns([2, 5, 1], vertical_alignment="bottom")
    with periodo:
        dias = PERIODOS[st.selectbox("Período", list(PERIODOS), index=1, key="periodo")]
    with sair:
        if st.button("Sair", key="sair", width="stretch"):
            st.session_state.pop("admin_senha", None)
            st.rerun()
    try:
        uso = cliente.administracao("uso", senha, dias=dias)
        abas = st.tabs(["Uso e custo", "Qualidade e segurança", "Bases de dados", "Avaliações"])
        with abas[0]:
            aba_de_uso(uso)
        with abas[1]:
            aba_de_qualidade(uso, senha)
        with abas[2]:
            aba_das_bases(senha)
        with abas[3]:
            aba_das_avaliacoes(senha)
    except cliente.SenhaRecusada:
        st.session_state.pop("admin_senha", None)
        st.error("A senha deixou de ser aceita. Entre de novo.")
    except cliente.ApiIndisponivel as erro:
        st.error(str(erro))


principal()
