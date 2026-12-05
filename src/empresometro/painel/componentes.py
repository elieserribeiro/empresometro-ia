"""Peças do painel que não dependem do Streamlit: HTML dos espaços e figuras do Plotly.

Todo texto vindo da API passa por `html.escape` antes de entrar em HTML: a análise é escrita por um
modelo de linguagem e os trechos vêm de documentos de terceiros.
"""

from __future__ import annotations

import datetime as dt
import re
from html import escape

import plotly.graph_objects as go

AZUL, LARANJA, TINTA, TINTA_SUAVE, LINHA = "#1f4e8c", "#b45309", "#14213a", "#55627a", "#d9dfe8"
VERMELHO = "#b42318"   # valores negativos, em cartões, gráficos e tabelas

ESTILO = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
html, body, [class*="st-"], .stMarkdown { font-family: "IBM Plex Sans", "Segoe UI", system-ui, sans-serif; }
/* Os ícones do Streamlit usam uma fonte própria; a regra acima não pode trocá-la. */
[data-testid="stIconMaterial"], span[class*="material-symbols"] { font-family: "Material Symbols Rounded" !important; }
.stApp { background: #f3f5f8; color: #14213a; }
.block-container { max-width: 1360px; padding-top: 1.4rem; padding-bottom: 3rem; }
header[data-testid="stHeader"] { background: transparent; }
.emp-topo { background: #14213a; color: #fff; border-radius: 12px; padding: 16px 22px; margin-bottom: 14px; }
.emp-topo .marca { font-family: Archivo, sans-serif; font-size: 22px; font-weight: 700; display: block; color: #fff; }
.emp-topo .lema { font-size: 13px; color: #c5d0e3; }
.emp-rotulo { font-size: 12px; font-weight: 600; color: #55627a; margin: 6px 0 6px; display: block; }
.emp-cartao { background: #fff; border: 1px solid #d9dfe8; border-radius: 12px; padding: 16px 18px; margin-bottom: 14px; }
.emp-cartao .titulo { font-family: Archivo, sans-serif; font-size: 22px; font-weight: 600; line-height: 1.25; margin: 0 0 4px; color: #14213a; display: block; }
.emp-pergunta { font-size: 14px; color: #55627a; margin: 0 0 10px; }
.emp-selos { display: flex; flex-wrap: wrap; gap: 8px; }
.emp-selo { font-size: 13px; background: #e7ebf1; color: #2b3a55; padding: 5px 11px; border-radius: 999px; }
.emp-selo.alerta { background: #fde2e2; color: #8a1c1c; font-weight: 600; }
.emp-selo.ok { background: #dcf3e6; color: #17643f; }
.emp-selo.aviso { background: #fdeecb; color: #6b4500; }
.emp-grade { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 14px; }
.emp-indicador { background: #fff; border: 1px solid #d9dfe8; border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; gap: 4px; }
.emp-indicador .nome { font-size: 13px; color: #55627a; }
.emp-indicador .valor { font-family: Archivo, sans-serif; font-size: 26px; font-weight: 600; color: #14213a; }
.emp-indicador .valor.neg, .emp-tabela td.neg { color: #b42318; }
.emp-indicador .nota { font-size: 12.5px; color: #55627a; }
.emp-tabela-caixa { overflow-x: auto; }
.emp-tabela { width: 100%; border-collapse: collapse; font-size: 14px; font-variant-numeric: tabular-nums; }
.emp-tabela caption { text-align: left; font-family: Archivo, sans-serif; font-weight: 600; font-size: 15px; padding-bottom: 6px; color: #14213a; }
.emp-tabela th { padding: 8px 10px; border-bottom: 1px solid #c3ccd9; font-weight: 600; color: #55627a; text-align: right; white-space: nowrap; }
.emp-tabela td { padding: 8px 10px; border-bottom: 1px solid #e7ebf1; text-align: right; white-space: nowrap; }
.emp-tabela th:first-child, .emp-tabela td:first-child { text-align: left; font-weight: 600; white-space: normal; }
.emp-tabela.texto th:nth-child(2), .emp-tabela.texto td:nth-child(2) { text-align: left; white-space: normal; }
.emp-analise p { font-size: 15px; line-height: 1.6; max-width: 72ch; margin: 0 0 10px; }
.emp-cit { font-size: 11.5px; font-weight: 600; color: #1f4e8c; background: #e3ecf8; border-radius: 6px; padding: 1px 6px; white-space: nowrap; }
.emp-atencao { background: #fdeecb; color: #6b4500; border-radius: 8px; padding: 10px 14px; font-size: 14px; line-height: 1.5; margin-top: 8px; }
.emp-fontes { margin: 0 !important; padding: 0 !important; list-style: none; }
.emp-fontes li { font-size: 14px !important; line-height: 1.55; margin: 0 !important; padding: 8px 0; border-bottom: 1px solid #e7ebf1; }
.emp-fontes li:last-child { border-bottom: 0; }
.emp-fontes a { color: #1f4e8c; }
.emp-fontes .trecho { display: block; color: #55627a; font-size: 13px; margin-top: 4px; }
.emp-conceito { font-size: 14.5px; line-height: 1.55; padding: 10px 0; border-bottom: 1px solid #e7ebf1; color: #14213a; }
.emp-conceito .nota { display: block; font-size: 12.5px; color: #55627a; margin-top: 4px; }
/* Coluna da direita: conceitos e histórico da conversa. */
.st-key-lateral div.stButton > button { border-color: #d9dfe8; color: #14213a; }
.st-key-lateral div.stButton > button div[data-testid="stMarkdownContainer"] { width: 100%; }
.st-key-lateral div.stButton > button p { text-align: left !important; font-size: 14px; width: 100%; }
.st-key-lateral .st-key-nova button p, .st-key-lateral .st-key-conceitos button p { text-align: center !important; }
.st-key-lateral .st-key-conceitos button { border-color: #1f4e8c; color: #1f4e8c; font-weight: 600; }
.emp-rodape { font-size: 12.5px; color: #55627a; margin-top: 4px; }
div.stButton > button { min-height: 44px; border-radius: 8px; border: 1px solid #1f4e8c; color: #1f4e8c; background: #fff; }
div.stButton > button:hover { background: #e3ecf8; color: #163a69; border-color: #163a69; }
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] { display: none !important; }
/* Caixa de pergunta: grande, logo abaixo do título. */
.st-key-caixa { background: #fff; border: 1px solid #c3ccd9; border-radius: 16px; padding: 16px 16px 14px; gap: 0.5rem;
  box-shadow: 0 2px 10px rgba(20, 33, 58, 0.06); margin-bottom: 4px; }
.st-key-caixa div[data-testid="stForm"] { border: 0; padding: 0; }
.st-key-caixa div[data-testid="stTextInput"], .st-key-caixa div[data-testid="stTextInput"] > div,
.st-key-caixa div[data-testid="stTextInputRootElement"] { height: 60px !important; min-height: 60px; }
.st-key-caixa div[data-testid="stTextInputRootElement"] { border: 1.5px solid #8a96ab !important; border-radius: 12px !important; background: #fff !important; }
.st-key-caixa div[data-testid="stTextInputRootElement"]:focus-within { border-color: #1f4e8c !important; }
.st-key-caixa input { font-size: 18px !important; padding: 0 16px !important; color: #14213a !important; height: 100% !important; background: #fff !important; }
.st-key-caixa input::placeholder { color: #6b7890 !important; opacity: 1; }
.st-key-caixa div[data-testid="stFormSubmitButton"] button, .st-key-caixa div[data-testid="stFormSubmitButton"] button:focus {
  min-height: 60px; border-radius: 12px; background: #1f4e8c !important; color: #fff !important;
  border: 1px solid #1f4e8c !important; font-weight: 600; }
.st-key-caixa div[data-testid="stFormSubmitButton"] button p { font-size: 16px; color: #fff !important; }
.st-key-caixa div[data-testid="stFormSubmitButton"] button:hover { background: #163a69 !important; }
.st-key-caixa p.emp-rodape { margin: 10px 2px 12px !important; font-size: 12.5px !important; line-height: 1.4; }
</style>
"""

TOPO = ('<div class="emp-topo" role="banner"><span class="marca">Empresômetro IA</span><span class="lema">Mais de 600 empresas. Cinco anos de informações. '
        'Uma única pergunta. Muitas respostas.</span></div>')


# A tradução automática do navegador troca números e rótulos ("Dívida líquida" vira "Dívida guar", "3,07x" vira
# "3.070") e derruba a tela com erro. A imagem do Docker já corrige a página base; isto vale para os outros casos.
SEM_TRADUCAO = """<script>
(function () {
  var raiz = document.documentElement;
  raiz.lang = "pt-BR"; raiz.setAttribute("translate", "no"); raiz.classList.add("notranslate");
  if (!document.querySelector('meta[name="google"]')) {
    var marca = document.createElement("meta"); marca.name = "google"; marca.content = "notranslate";
    document.head.appendChild(marca);
  }
})();
</script>"""


def sem_traducao() -> None:
    """Declara a página em português e pede ao navegador que não a traduza."""
    import streamlit as st

    try:
        st.html(SEM_TRADUCAO, unsafe_allow_javascript=True)
    except Exception:  # noqa: BLE001 - versão do Streamlit sem esse recurso: a página segue como está
        pass


def ligacao(pagina: str, texto: str, endereco: str) -> None:
    """Atalho para outra página do painel, sem perder a sessão (a conversa e a senha da área administrativa).

    `pagina` é o arquivo, relativo à página principal; `endereco` é o caminho usado se o Streamlit não
    reconhecer o arquivo como página (acontece quando uma página é aberta sozinha, fora do painel).
    """
    import streamlit as st

    try:
        st.page_link(pagina, label=texto)
    except Exception:  # noqa: BLE001
        st.markdown(f'<a href="{escape(endereco)}" target="_self">{escape(texto)}</a>', unsafe_allow_html=True)


def rotulo(numero: int, texto: str) -> str:
    return f'<span class="emp-rotulo">{numero} · {escape(texto)}</span>'


def data_br(iso: str | None) -> str:
    """'2026-09-30' vira '30/09/2026'; qualquer outra coisa volta como veio."""
    try:
        return dt.date.fromisoformat(iso or "").strftime("%d/%m/%Y")
    except ValueError:
        return iso or ""


def periodo_do_indicador(indicador: dict) -> str:
    data = data_br(indicador.get("data"))
    if indicador.get("periodo") == "12M":
        return f"12 meses até {data}"
    return f"Exercício de {data[-4:]}" if data else "Exercício anual"


def contexto(resposta: dict) -> str:
    """Espaço 1: título, a pergunta feita e os selos de contexto."""
    companhia = resposta.get("companhia") or {}
    selos = []
    situacao = companhia.get("situacao_emissor")
    if situacao and situacao.strip().lower() not in ("fase operacional", ""):
        selos.append(f'<span class="emp-selo alerta">{escape(situacao)}</span>')
    if companhia.get("setor"):
        selos.append(f'<span class="emp-selo">Setor na CVM: {escape(str(companhia["setor"]))}</span>')
    if resposta.get("periodo"):
        selos.append(f'<span class="emp-selo">{escape(resposta["periodo"])}</span>')
    nomes = {"financeira": "Pergunta sobre números", "documental": "Pergunta sobre documentos",
             "ambas": "Visão geral", "comparacao": "Comparação", "ranking": "Ranking", "macro": "Macroeconomia"}
    if resposta.get("tipo") in nomes:
        selos.append(f'<span class="emp-selo">{nomes[resposta["tipo"]]}</span>')
    return (f'<div class="emp-cartao"><span class="titulo" role="heading" aria-level="2">'
            f'{escape(resposta.get("titulo") or "Resposta")}</span>'
            f'<p class="emp-pergunta">{escape(resposta.get("pergunta") or "")}</p>'
            f'<div class="emp-selos">{"".join(selos)}</div></div>')


def indicadores(lista: list[dict]) -> str:
    """Espaço 2: um cartão por indicador, com o período do número e a mediana do setor."""
    cartoes = []
    for i in lista:
        notas = [periodo_do_indicador(i)]
        if i.get("texto_mediana"):
            notas.append(f"Mediana do setor: {i['texto_mediana']}")
        cartoes.append(
            f'<div class="emp-indicador"><span class="nome">{escape(i["nome"])}</span>'
            f'<span class="valor{" neg" if (i.get("valor") or 0) < 0 else ""}">{escape(_curto(i["texto"]))}</span>'
            + "".join(f'<span class="nota">{escape(n)}</span>' for n in notas) + "</div>")
    return f'<div class="emp-grade">{"".join(cartoes)}</div>'


def _curto(texto: str) -> str:
    """Nos cartões, 'R$ 589,94 bilhões' vira 'R$ 589,94 bi', para caber em uma linha."""
    for longo, curto in ((" bilhões", " bi"), (" bilhão", " bi"), (" milhões", " mi"), (" milhão", " mi")):
        texto = texto.replace(longo, curto)
    return texto


def _numero_br(valor: float, casas: int) -> str:
    return f"{valor:,.{casas}f}".replace(",", "@").replace(".", ",").replace("@", ".")


def escala(valores: list[float], unidade: str) -> tuple[float, str, str, int]:
    """Divisor, prefixo, sufixo e casas decimais para mostrar os valores de um gráfico."""
    if unidade == "x":
        return 1, "", "x", 2
    if unidade.startswith("%"):          # '%' e '% a.a.'
        return 1, "", "%", 2 if "a.a." in unidade else 1
    if unidade == "R$/US$":
        return 1, "R$ ", "", 2
    if unidade == "contagem":            # quantidades inteiras, como perguntas por dia
        return 1, "", "", 0
    if unidade == "s":
        return 1, "", " s", 1
    if unidade != "R$":
        return 1, "", "", 1
    maior = max((abs(v) for v in valores), default=0)
    for divisor, sufixo in ((1e9, " bi"), (1e6, " mi"), (1e3, " mil")):
        if maior >= divisor:
            return divisor, "R$ ", sufixo, 1
    return 1, "R$ ", "", 2


def figura(grafico: dict, cor: str = AZUL) -> go.Figure:
    """Espaço 3: barras ou linha, com o valor escrito em cada ponto."""
    pontos = [p for p in grafico.get("pontos", []) if p.get("valor") is not None]
    rotulos = [str(p["rotulo"]) for p in pontos]
    valores = [float(p["valor"]) for p in pontos]
    unidade = grafico.get("unidade", "")
    divisor, prefixo, sufixo, casas = escala(valores, unidade)
    # O sinal vem antes do "R$", como nos cartões: "-R$ 8,2 bi".
    textos = [f"{'-' if v < 0 else ''}{prefixo}{_numero_br(abs(v) / divisor, casas)}{sufixo}" for v in valores]
    deitado = grafico.get("tipo") != "linha" and any(len(r) > 12 for r in rotulos)
    # Valores negativos em vermelho: na barra (ou no ponto) e no número escrito.
    cores = [VERMELHO if v < 0 else cor for v in valores]
    cores_do_texto = [VERMELHO if v < 0 else TINTA for v in valores]
    if grafico.get("tipo") == "linha":
        traco = go.Scatter(x=rotulos, y=valores, mode="lines+markers+text", text=textos, textposition="top center",
                           line={"color": cor, "width": 2.5}, marker={"size": 7, "color": cores},
                           textfont={"size": 12, "color": cores_do_texto}, cliponaxis=False)
    elif deitado:
        # Nomes de companhias são longos: barras deitadas, a maior em cima.
        curtos = [r if len(r) <= 34 else r[:33] + "…" for r in rotulos]
        traco = go.Bar(y=curtos[::-1], x=valores[::-1], text=textos[::-1], orientation="h",
                       marker_color=cores[::-1], textfont={"size": 12, "color": cores_do_texto[::-1]},
                       textposition="outside", cliponaxis=False)
    else:
        traco = go.Bar(x=rotulos, y=valores, text=textos, marker_color=cores, textposition="outside",
                       textfont={"size": 12, "color": cores_do_texto}, cliponaxis=False)
    fig = go.Figure(traco)
    fig.update_traces(hovertemplate="%{text}<extra></extra>")
    fig.update_layout(
        title={"text": grafico.get("titulo", ""), "font": {"family": "Archivo, sans-serif", "size": 16, "color": TINTA}},
        height=max(300, 34 * len(rotulos) + 110) if deitado else 300,
        margin={"l": 10, "r": 56 if deitado else 20, "t": 48, "b": 10}, paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font={"family": "IBM Plex Sans, sans-serif", "color": TINTA_SUAVE, "size": 12}, showlegend=False,
    )
    eixo_de_valores = {"showgrid": False, "showticklabels": False, "zeroline": True, "zerolinecolor": "#c3ccd9"}
    eixo_de_rotulos = {"type": "category", "showgrid": False, "linecolor": "#c3ccd9"}
    if deitado:
        # Folga dos dois lados: o valor escrito fora da barra não pode cair sobre o nome da companhia
        # (barras negativas) nem ser cortado (barras positivas).
        menor, maior = min(valores + [0]), max(valores + [0])
        folga = (maior - menor or 1) * 0.14
        eixo_de_valores["range"] = [menor - (folga if menor < 0 else 0), maior + folga]
        fig.update_layout(xaxis=eixo_de_valores, yaxis={**eixo_de_rotulos, "automargin": True})
    else:
        fig.update_layout(xaxis=eixo_de_rotulos, yaxis=eixo_de_valores)
    return fig


# Célula com valor negativo: "-17,7%", "-R$ 7,20 bilhões", "-0,45x".
_NEGATIVO = re.compile(r"^\s*[-−]\s*(R\$\s*)?\d")


def tabela(dados: dict) -> str:
    """Espaço 4: tabela com rolagem lateral em telas estreitas."""
    colunas, linhas = dados.get("colunas", []), dados.get("linhas", [])
    # Ranking e comparação têm um nome na segunda coluna; ele fica alinhado à esquerda.
    texto = len(colunas) > 1 and colunas[1].lower() in ("companhia", "empresa")
    cabecalho = "".join(f"<th>{escape(str(c))}</th>" for c in colunas)
    corpo = "".join("<tr>" + "".join(
        f'<td{" class=\"neg\"" if _NEGATIVO.match(str(c)) else ""}>{escape(str(c))}</td>' for c in linha) + "</tr>"
        for linha in linhas)
    return (f'<div class="emp-tabela-caixa"><table class="emp-tabela{" texto" if texto else ""}">'
            f'<caption>{escape(dados.get("titulo", ""))}</caption>'
            f"<thead><tr>{cabecalho}</tr></thead><tbody>{corpo}</tbody></table></div>")


def analise(texto: str, alertas: list[str]) -> str:
    """Espaço 5: o texto da análise, com as citações em destaque, e os pontos de atenção."""
    paragrafos = []
    for paragrafo in re.split(r"\n\s*\n", (texto or "").strip()):
        seguro = escape(" ".join(paragrafo.split()))
        seguro = re.sub(r"\[([FD]\d+)\]", r'<span class="emp-cit">\1</span>', seguro)
        if seguro:
            paragrafos.append(f"<p>{seguro}</p>")
    avisos = "".join(f'<div class="emp-atencao">{escape(a)}</div>' for a in alertas)
    return f'<div class="emp-cartao emp-analise">{"".join(paragrafos)}{avisos}</div>'


def _link_seguro(link: str | None) -> str | None:
    return link if link and link.startswith(("https://", "http://")) else None


def fontes(lista: list[dict]) -> str:
    """Espaço 6: cada fonte com data, página, link e, nos documentos, o trecho usado."""
    itens = []
    for f in lista:
        detalhes = [d for d in (data_br(f.get("data")), f"página {f['pagina']}" if f.get("pagina") else "") if d]
        linha = f'<span class="emp-cit">{escape(f["id"])}</span> {escape(f.get("descricao") or "")}'
        if detalhes:
            linha += f' <span style="color:#55627a">({escape(", ".join(detalhes))})</span>'
        link = _link_seguro(f.get("link"))
        if link:
            linha += f' <a href="{escape(link, quote=True)}" target="_blank" rel="noopener noreferrer">Abrir a fonte</a>'
        if f.get("trecho"):
            trecho = " ".join(f["trecho"].split())
            linha += f'<span class="trecho">“{escape(trecho[:420])}{"…" if len(trecho) > 420 else ""}”</span>'
        itens.append(f"<li>{linha}</li>")
    return f'<div class="emp-cartao"><ul class="emp-fontes">{"".join(itens)}</ul></div>'


def conferencia(resposta: dict) -> str:
    """Selo com o resultado da auditoria automática e o consumo da pergunta."""
    auditoria, uso = resposta.get("auditoria"), resposta.get("uso") or {}
    partes = []
    if resposta.get("bloqueada"):
        partes.append('<span class="emp-selo aviso">Pergunta recusada pelas proteções</span>')
    elif auditoria:
        if auditoria.get("aprovada"):
            partes.append('<span class="emp-selo ok">Conferência automática: números e citações aprovados</span>')
        else:
            partes.append('<span class="emp-selo aviso">Conferência automática: há itens não confirmados</span>')
    if uso.get("chamadas"):
        segundos = _numero_br(float(uso.get("segundos", 0)), 1)
        partes.append(f'<span class="emp-selo">{escape(str(uso.get("modelo", "")))} · {segundos} s</span>')
    return f'<div class="emp-selos" style="margin-bottom:14px">{"".join(partes)}</div>' if partes else ""


def _simples(texto: str) -> str:
    return " ".join(str(texto).lower().split())


def sugestoes_novas(sugestoes: list[str], feitas: list[str], quantas: int = 3) -> list[str]:
    """As primeiras sugestões que ainda não foram perguntadas nesta conversa."""
    ja = {_simples(f) for f in feitas}
    return [s for s in dict.fromkeys(sugestoes) if _simples(s) not in ja][:quantas]


def textos_da_resposta(resposta: dict) -> str:
    """Todo texto de rótulo da resposta (indicadores, gráficos, tabelas), para achar os conceitos citados."""
    partes = [i.get("nome", "") for i in resposta.get("indicadores", [])]
    partes += [g.get("titulo", "") for g in resposta.get("graficos", [])]
    for t in resposta.get("tabelas", []):
        partes += [t.get("titulo", ""), *map(str, t.get("colunas", []))]
        partes += [str(linha[0]) for linha in t.get("linhas", []) if linha]
    if any(i.get("texto_mediana") for i in resposta.get("indicadores", [])):
        partes.append("Mediana do setor")
    partes += [periodo_do_indicador(i) for i in resposta.get("indicadores", [])]
    return _simples(" | ".join(partes))


def conceitos_da_resposta(conceitos: list[dict], resposta: dict) -> tuple[list[dict], list[dict]]:
    """Separa os conceitos em: os que aparecem na resposta que está na tela e os demais."""
    texto = textos_da_resposta(resposta)
    # Compara pelo nome sem o complemento entre parênteses: "ROE (retorno sobre o patrimônio)" casa com "ROE".
    presentes = [c for c in conceitos if re.search(
        r"(?<![\w/])" + re.escape(_simples(c["termo"].split(" (")[0])) + r"(?![\w/])", texto)]
    return presentes, [c for c in conceitos if c not in presentes]


def conceito(item: dict) -> str:
    partes = [f'<strong>{escape(item["termo"])}</strong><br>{escape(item["explicacao"])}']
    if item.get("calculo"):
        partes.append(f'<span class="nota">Como é calculado: {escape(item["calculo"])}</span>')
    if item.get("observacao"):
        partes.append(f'<span class="nota">Atenção: {escape(item["observacao"])}</span>')
    return f'<div class="emp-conceito">{"".join(partes)}</div>'
