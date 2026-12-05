"""Ferramentas determinísticas dos agentes: consultas prontas ao banco e a busca nos documentos.

O modelo de linguagem nunca escreve SQL nem calcula números. Ele só diz qual companhia
e qual assunto; as consultas abaixo são fixas e os valores já saem formatados.
"""

from __future__ import annotations

import datetime as dt
import difflib
import html
import re
import unicodedata

import psycopg

from ..documentos import busca
from . import rastreio
from .contratos import Fonte, Grafico, IndicadorPainel, Tabela
from .formato import formatar

# Indicadores do raio-X, por tipo de companhia, na ordem em que aparecem no painel.
INDICADORES_DO_RAIO_X = {
    "COMUM": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_EBITDA", "MARGEM_LIQUIDA", "ROE",
              "DIVIDA_LIQUIDA_EBITDA", "LIQUIDEZ_CORRENTE", "FLUXO_CAIXA_OPERACIONAL"],
    "BANCO": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_LIQUIDA", "ROE", "INDICE_EFICIENCIA",
              "ALAVANCAGEM", "INDICE_BASILEIA", "INADIMPLENCIA"],
    "SEGURADORA": ["RECEITA_LIQUIDA", "LUCRO_LIQUIDO", "MARGEM_LIQUIDA", "ROE", "LIQUIDEZ_CORRENTE",
                   "ENDIVIDAMENTO_GERAL"],
}
EXERCICIOS_NO_HISTORICO = 5
MINIMO_PARA_MEDIANA = 5       # companhias do setor necessárias para mostrar a mediana
MINIMO_NO_RANKING = 5         # o filtro por porte só vale se sobrarem ao menos estas companhias

# Séries macroeconômicas que os agentes podem consultar: chave -> (fonte, código, nome curto, unidade, resumo anual).
# Resumo anual: "fim" usa o último valor do ano; "media" usa a média dos valores do ano.
SERIES_MACRO = {
    "SELIC": ("BCB SGS", "432", "Taxa Selic (meta, fim do ano)", "% a.a.", "fim"),
    "IPCA": ("BCB SGS", "13522", "IPCA acumulado em 12 meses (fim do ano)", "%", "fim"),
    "DOLAR": ("BCB SGS", "3698", "Dólar comercial (média do ano)", "R$/US$", "media"),
    "PIB": ("IBGE SIDRA", "5932/6561/90707", "PIB: variação real contra um ano antes (média dos trimestres)", "%", "media"),
    "DESEMPREGO": ("BCB SGS", "24369", "Taxa de desocupação (média do ano)", "%", "media"),
    "JUROS_CREDITO": ("BCB SGS", "20714", "Taxa média de juros do crédito (média do ano)", "% a.a.", "media"),
    "INADIMPLENCIA": ("BCB SGS", "21082", "Inadimplência da carteira de crédito (fim do ano)", "%", "fim"),
    "VAREJO": ("BCB SGS", "1455", "Volume de vendas no varejo (índice, média do ano)", "índice", "media"),
    "INDUSTRIA": ("BCB SGS", "21859", "Produção industrial (índice, média do ano)", "índice", "media"),
}
INDICADORES_COM_MACRO = ["MARGEM_LIQUIDA", "ROE", "DIVIDA_LIQUIDA_EBITDA"]
PRIMEIRO_ANO_MACRO = 2021
PALAVRAS_SOCIETARIAS = {"sa", "s", "a", "cia", "companhia", "holding", "participacoes", "do", "da", "de", "e",
                        "em", "recuperacao", "judicial", "brasil", "banco", "grupo"}
ARTIGOS = {"o", "os", "as", "dos", "das", "no", "na"}
# Siglas e nomes populares que não constam no cadastro da CVM, e o nome pelo qual a companhia é procurada.
# Vale só quando a menção inteira é o apelido ("BB", e não "BB Seguridade").
APELIDOS = {
    "bb": "banco do brasil",
    "vivo": "telefonica brasil",
    "gpa": "companhia brasileira de distribuicao",
    "magalu": "magazine luiza",
    "arezzo": "azzas 2154",
}
SEMELHANCA_MINIMA = 0.8       # nome com erro de digitação: "petrobraz" e "petrobras" têm 0,89
TAMANHO_MINIMO_APROXIMADO = 5  # palavras curtas ("vale", "oi") só valem escritas certo


def _normalizar(texto: str) -> str:
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


# A situação da companhia aparece no selo do painel; no nome, só alonga o título.
SITUACAO_NO_NOME = re.compile(
    r"\s*[-–—]?\s*\bEM\s+(RECUPERA[ÇC][ÃA]O\s+(EXTRA)?JUDICIAL|LIQUIDA[ÇC][ÃA]O(\s+EXTRAJUDICIAL)?)\s*$",
    re.IGNORECASE)


def sem_situacao(nome: str) -> str:
    """Tira do fim do nome a situação da companhia ("LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL" vira "LIGHT S.A.")."""
    return SITUACAO_NO_NOME.sub("", nome).strip() or nome


def nome_de_tela(denominacao: str, comercial: str | None, universo: list[tuple[str, str | None]] | None = None) -> str:
    """O nome mostrado no painel: o nome comercial informado à CVM, quando existe e é utilizável.

    O nome de registro (denominação) continua nas fontes. O nome comercial só é usado quando todas as
    suas palavras aparecem no nome de registro ("USIMINAS" em "USINAS SID DE MINAS GERAIS S.A.-USIMINAS").
    O cadastro da CVM guarda nomes comerciais antigos de companhias que mudaram de nome ("ENERSUL" para a
    Energisa Mato Grosso do Sul, "BANDEIRANTE" para a EDP São Paulo); esses são descartados, assim como
    os vazios, os curtos demais e os mais longos que a denominação.

    `universo` são as outras companhias entre as quais o nome precisa ser inconfundível, como pares
    (denominação, nome comercial). Se o nome comercial for a sigla de um grupo e aparecer também no nome
    de outra companhia ("CPFL" para a Companhia Paulista de Força e Luz, com a CPFL Energia e a CPFL
    Geração no mesmo cadastro), vale o nome de registro.
    """
    registrado = sem_situacao(denominacao)
    comercial = " ".join((comercial or "").split())
    if len(comercial) < 3 or len(comercial) >= len(denominacao):
        return registrado
    registro = set(_normalizar(denominacao).split())
    palavras = [p for p in _normalizar(comercial).split() if p not in PALAVRAS_SOCIETARIAS]
    if not palavras or any(p not in registro for p in palavras):
        return registrado
    for outra, outro_comercial in universo or []:
        if outra == denominacao:
            continue
        termos = set(_normalizar(f"{outra} {outro_comercial or ''}").split())
        if all(p in termos for p in palavras):
            return registrado
    return sem_situacao(comercial)


def _e_holding(setor_cvm: str | None) -> bool:
    """A CVM classifica as holdings em setores que começam por "Emp. Adm. Part."."""
    return _normalizar(setor_cvm or "").startswith("emp adm part")


def nomes_distintos(pares: list[tuple[str, str]]) -> list[str]:
    """Nomes de tela para uma lista de (denominação, nome de tela); os repetidos voltam à denominação.

    Controladas de um mesmo grupo costumam ter o mesmo nome comercial; numa tabela, isso confundiria.
    """
    vezes: dict[str, int] = {}
    for _, tela in pares:
        vezes[_normalizar(tela)] = vezes.get(_normalizar(tela), 0) + 1
    return [sem_situacao(denominacao) if vezes[_normalizar(tela)] > 1 else tela for denominacao, tela in pares]


def tem_documentos(conn: psycopg.Connection, companhia_id: int) -> bool:
    return conn.execute("SELECT EXISTS (SELECT 1 FROM documento_texto WHERE companhia_id = %s)",
                        (companhia_id,)).fetchone()[0]


def identificar_companhia(conn: psycopg.Connection, mencao: str) -> list[dict]:
    """Companhias cujo nome combina com a menção, da mais provável para a menos.

    Ordem: mais palavras da menção encontradas no nome; depois ativas; depois a maior receita líquida.
    Holding e controlada publicam a mesma receita consolidada ("Metalúrgica Gerdau" e "Gerdau S.A.");
    quando as receitas são praticamente iguais, a que não é holding vem primeiro.

    Se nenhum nome combina, a busca é refeita aceitando palavras parecidas, para tolerar erro de digitação
    ("Petrobraz", "Embrear"). Nesse caso cada companhia devolvida traz a chave "aproximada", com a menção
    original, e a resposta avisa o usuário de que o nome foi corrigido.
    """
    alvo = _normalizar(mencao)
    # O apelido vale com ou sem o artigo e as palavras societárias em volta ("o BB", "banco BB").
    sem_enfeite = " ".join(p for p in alvo.split() if p not in PALAVRAS_SOCIETARIAS | ARTIGOS)
    alvo = APELIDOS.get(alvo) or APELIDOS.get(sem_enfeite) or alvo
    palavras = [p for p in alvo.split() if p not in PALAVRAS_SOCIETARIAS | ARTIGOS] or alvo.split()
    if not palavras:
        return []
    linhas = conn.execute(
        """
        SELECT c.id, c.cd_cvm, c.denominacao, c.nome_comercial, c.ativa, c.situacao_emissor,
               s.nome_cvm, s.setor_base,
               (SELECT v.valor FROM indicador_valor v
                 WHERE v.companhia_id = c.id AND v.codigo = 'RECEITA_LIQUIDA' AND v.periodo = 'ANUAL'
                   AND v.valor IS NOT NULL
                 ORDER BY v.dt_referencia DESC LIMIT 1) AS receita
        FROM companhia c LEFT JOIN setor s ON s.id = c.setor_id
        """
    ).fetchall()
    def parecida(palavra: str, termos: set[str]) -> bool:
        return len(palavra) >= TAMANHO_MINIMO_APROXIMADO and any(
            abs(len(t) - len(palavra)) <= 2
            and difflib.SequenceMatcher(None, palavra, t).ratio() >= SEMELHANCA_MINIMA for t in termos)

    def procurar(aproximar: bool) -> list[dict]:
        achadas = []
        for (cid, cd_cvm, denominacao, comercial, ativa, situacao, setor, setor_base, receita) in linhas:
            termos = set(_normalizar(f"{denominacao} {comercial or ''}").split())
            # Palavra inteira vale 2; começo de palavra vale 1 ("petro" em "petrobras"), assim como a
            # palavra parecida, que só entra na segunda busca.
            notas = [2 if p in termos else 1 if len(p) >= 4 and any(t.startswith(p) for t in termos)
                     else 1 if aproximar and parecida(p, termos) else 0 for p in palavras]
            if all(notas):
                achadas.append({
                    "id": cid, "cd_cvm": cd_cvm, "denominacao": denominacao,
                    "nome": nome_de_tela(denominacao, comercial), "ativa": ativa,
                    "situacao_emissor": situacao, "setor": setor, "setor_base": setor_base,
                    "holding": _e_holding(setor), **({"aproximada": mencao.strip()} if aproximar else {}),
                    "_grupo": (-sum(notas), not ativa), "_receita": float(receita) if receita is not None else 0.0,
                })
        return achadas

    candidatas = procurar(aproximar=False) or procurar(aproximar=True)
    candidatas.sort(key=lambda c: (c["_grupo"], -c["_receita"], c["denominacao"]))
    # Receitas praticamente iguais (até 5% de diferença): a que não é holding passa à frente.
    for i in range(len(candidatas) - 1):
        a, b = candidatas[i], candidatas[i + 1]
        if (a["_grupo"] == b["_grupo"] and a["holding"] and not b["holding"]
                and b["_receita"] > 0 and b["_receita"] >= 0.95 * a["_receita"]):
            candidatas[i], candidatas[i + 1] = b, a
    # O nome de tela precisa ser inconfundível entre as companhias ativas do cadastro.
    ativas = [(denominacao, comercial) for (_, _, denominacao, comercial, ativa, *_resto) in linhas if ativa]
    comerciais = {denominacao: comercial for (_, _, denominacao, comercial, *_resto) in linhas}
    for c in candidatas:
        del c["_grupo"], c["_receita"]
        c["nome"] = nome_de_tela(c["denominacao"], comerciais.get(c["denominacao"]), ativas)
    return candidatas


def raio_x(conn: psycopg.Connection, companhia: dict) -> dict:
    """Indicadores-chave da companhia: histórico anual, últimos 12 meses e mediana do setor."""
    cid = companhia["id"]
    plano = conn.execute(
        "SELECT plano FROM indicador_valor WHERE companhia_id = %s AND periodo = 'ANUAL' "
        "ORDER BY dt_referencia DESC LIMIT 1", (cid,)
    ).fetchone()
    if plano is None:
        return {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "alertas": [
            "A companhia não tem demonstrações anuais na janela de dados; não há indicadores calculados."], "periodo": None}
    codigos = INDICADORES_DO_RAIO_X.get(plano[0], INDICADORES_DO_RAIO_X["COMUM"])
    catalogo = _nomes_dos_indicadores(conn, codigos, plano[0])
    valores = conn.execute(
        "SELECT codigo, periodo, dt_referencia, valor, escopo FROM indicador_valor "
        "WHERE companhia_id = %s AND codigo = ANY(%s) ORDER BY dt_referencia",
        (cid, codigos),
    ).fetchall()
    anuais = sorted({d for _, periodo, d, _, _ in valores if periodo == "ANUAL"})[-EXERCICIOS_NO_HISTORICO:]
    ultimo_anual = anuais[-1]
    doze_meses = [d for _, periodo, d, v, _ in valores if periodo == "12M" and v is not None and d > ultimo_anual]
    ultimo_12m = max(doze_meses) if doze_meses else None
    por_chave = {(codigo, periodo, d): v for codigo, periodo, d, v, _ in valores}
    escopo = next((e for _, periodo, d, _, e in valores if periodo == "ANUAL" and d == ultimo_anual), None)

    medianas = {}
    if companhia.get("setor_base"):
        medianas = {
            codigo: (mediana, quantidade) for codigo, mediana, quantidade in conn.execute(
                """
                SELECT v.codigo, percentile_cont(0.5) WITHIN GROUP (ORDER BY v.valor), count(*)
                FROM indicador_valor v
                JOIN companhia c ON c.id = v.companhia_id JOIN setor s ON s.id = c.setor_id
                JOIN indicador i ON i.codigo = v.codigo
                WHERE s.setor_base = %s AND v.periodo = 'ANUAL' AND v.dt_referencia = %s
                  AND v.codigo = ANY(%s) AND v.valor IS NOT NULL AND i.unidade <> 'R$'
                GROUP BY v.codigo
                """, (companhia["setor_base"], ultimo_anual, codigos)).fetchall()
        }

    indicadores, graficos = [], []
    referencia, periodo_ref = (ultimo_12m, "12M") if ultimo_12m else (ultimo_anual, "ANUAL")
    for codigo in codigos:
        if codigo not in catalogo:
            continue
        nome, unidade = catalogo[codigo]
        historico = [(d, por_chave.get((codigo, "ANUAL", d))) for d in anuais]
        if all(v is None for _, v in historico):
            continue
        # O cartão mostra os últimos 12 meses quando existem; senão, o último exercício.
        valor, data, periodo = por_chave.get((codigo, periodo_ref, referencia)), referencia, periodo_ref
        if valor is None:
            valor, data, periodo = por_chave.get((codigo, "ANUAL", ultimo_anual)), ultimo_anual, "ANUAL"
        mediana, quantidade = medianas.get(codigo, (None, 0))
        if quantidade < MINIMO_PARA_MEDIANA:
            mediana = None
        indicadores.append(IndicadorPainel(
            codigo=codigo, nome=nome, unidade=unidade, periodo=periodo, data=data.isoformat(),
            valor=float(valor) if valor is not None else None, texto=formatar(valor, unidade),
            mediana_setor=float(mediana) if mediana is not None else None,
            texto_mediana=formatar(mediana, unidade) if mediana is not None else None,
        ))
        graficos.append(Grafico(
            tipo="barras", titulo=nome, unidade=unidade,
            pontos=[{"rotulo": str(d.year), "valor": float(v) if v is not None else None} for d, v in historico],
        ))

    tabela = Tabela(
        titulo="Histórico anual", colunas=["Indicador"] + [str(d.year) for d in anuais],
        linhas=[[catalogo[c][0]] + [formatar(por_chave.get((c, "ANUAL", d)), catalogo[c][1]) for d in anuais]
                for c in codigos if c in catalogo and any(por_chave.get((c, "ANUAL", d)) is not None for d in anuais)],
    )
    alertas = [detalhe for (detalhe,) in conn.execute(
        "SELECT DISTINCT detalhe FROM alerta_qualidade WHERE companhia_id = %s ORDER BY 1 LIMIT 5", (cid,)).fetchall()]
    base = {"con": "consolidadas", "ind": "individuais"}.get((escopo or "").lower(), "padronizadas")
    fonte = Fonte(
        id="F1", tipo="indicadores", data=referencia.isoformat(),
        descricao=f"Indicadores calculados pelo Empresômetro IA a partir das demonstrações {base} "
                  f"(DFP e ITR) enviadas à CVM por {companhia['denominacao']}.",
        link="https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp",
    )
    periodo = f"Exercícios de {anuais[0].year} a {anuais[-1].year}" + (
        f" e 12 meses até {ultimo_12m:%d/%m/%Y}" if ultimo_12m else "")
    return {"indicadores": indicadores, "graficos": graficos[:4], "tabelas": [tabela], "fontes": [fonte],
            "alertas": alertas, "periodo": periodo}


def _fonte_dos_indicadores(descricao: str, data) -> Fonte:
    return Fonte(id="F1", tipo="indicadores", data=data.isoformat() if data else None, descricao=descricao,
                 link="https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp")


# Nomes que mudam conforme o plano de contas. Em banco, a linha 3.01 da demonstração de resultado são as
# receitas de intermediação financeira; chamá-la de "receita líquida" confunde quem conhece o setor.
NOMES_POR_PLANO = {("BANCO", "RECEITA_LIQUIDA"): "Receitas de intermediação"}
SETORES_DE_BANCO = {"bancos"}


def posicao_no_setor(conn: psycopg.Connection, companhia: dict) -> Tabela | None:
    """A posição da companhia em cada indicador do raio-X, entre as companhias do setor no último exercício.

    Entram todas as companhias do setor que entregaram demonstração naquele exercício, a mesma regra da
    mediana. Devolve None se a companhia não tem setor, não tem exercício anual ou o setor é pequeno demais.
    """
    setor = companhia.get("setor_base")
    if not setor:
        return None
    linha = conn.execute(
        "SELECT plano, dt_referencia FROM indicador_valor WHERE companhia_id = %s AND periodo = 'ANUAL' "
        "ORDER BY dt_referencia DESC LIMIT 1", (companhia["id"],)).fetchone()
    if linha is None:
        return None
    plano, data = linha
    codigos = INDICADORES_DO_RAIO_X.get(plano, INDICADORES_DO_RAIO_X["COMUM"])
    catalogo = _nomes_dos_indicadores(conn, codigos, plano)
    do_setor = ("FROM indicador_valor o JOIN companhia c ON c.id = o.companhia_id JOIN setor s ON s.id = c.setor_id "
                "WHERE s.setor_base = %(setor)s AND o.codigo = v.codigo AND o.periodo = 'ANUAL' "
                "AND o.dt_referencia = v.dt_referencia AND o.valor IS NOT NULL")
    posicoes = {codigo: (valor, total, maiores, mediana) for codigo, valor, total, maiores, mediana in conn.execute(
        f"""
        SELECT v.codigo, v.valor,
               (SELECT count(*) {do_setor}),
               (SELECT count(*) {do_setor} AND o.valor > v.valor),
               (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY o.valor) {do_setor})
        FROM indicador_valor v
        WHERE v.companhia_id = %(cid)s AND v.periodo = 'ANUAL' AND v.dt_referencia = %(data)s
          AND v.codigo = ANY(%(codigos)s) AND v.valor IS NOT NULL
        """, {"setor": setor, "cid": companhia["id"], "data": data, "codigos": codigos}).fetchall()}
    linhas = []
    for codigo in codigos:
        if codigo not in posicoes or codigo not in catalogo:
            continue
        valor, total, maiores, mediana = posicoes[codigo]
        if total < MINIMO_PARA_MEDIANA:
            continue
        nome, unidade = catalogo[codigo]
        linhas.append([nome, formatar(valor, unidade), formatar(mediana, unidade), f"{maiores + 1}ª maior de {total}"])
    if not linhas:
        return None
    return Tabela(titulo=f"Posição no setor {setor} ({data.year})",
                  colunas=["Indicador", companhia.get("nome") or companhia["denominacao"], "Mediana do setor", "Posição"],
                  linhas=linhas)


def _nomes_dos_indicadores(conn: psycopg.Connection, codigos: list[str],
                           plano: str | None = None) -> dict[str, tuple[str, str]]:
    """Nome e unidade de cada indicador. `plano` troca os nomes que dependem do plano de contas."""
    return {codigo: (NOMES_POR_PLANO.get((plano, codigo), nome), unidade) for codigo, nome, unidade in conn.execute(
        "SELECT codigo, nome, unidade FROM indicador WHERE codigo = ANY(%s)", (codigos,)).fetchall()}


def _plano_comum(conn: psycopg.Connection, ids: list[int]) -> str | None:
    """O plano de contas das companhias, quando é o mesmo para todas; senão, None."""
    planos = {plano for (plano,) in conn.execute(
        "SELECT DISTINCT ON (companhia_id) plano FROM indicador_valor WHERE companhia_id = ANY(%s) "
        "AND periodo = 'ANUAL' ORDER BY companhia_id, dt_referencia DESC", (ids,)).fetchall()}
    return planos.pop() if len(planos) == 1 else None


def comparar(conn: psycopg.Connection, companhias: list[dict], codigos: list[str] | None = None) -> dict:
    """Indicadores de várias companhias lado a lado, no último exercício anual comum a todas."""
    ids = [c["id"] for c in companhias]
    if not codigos:
        plano = conn.execute(
            "SELECT plano FROM indicador_valor WHERE companhia_id = %s AND periodo = 'ANUAL' "
            "ORDER BY dt_referencia DESC LIMIT 1", (ids[0],)).fetchone()
        codigos = INDICADORES_DO_RAIO_X.get(plano[0] if plano else "COMUM", INDICADORES_DO_RAIO_X["COMUM"])
    catalogo = _nomes_dos_indicadores(conn, codigos, _plano_comum(conn, ids))
    codigos = [c for c in codigos if c in catalogo]
    data = conn.execute(
        "SELECT dt_referencia FROM indicador_valor WHERE companhia_id = ANY(%s) AND periodo = 'ANUAL' "
        "AND valor IS NOT NULL GROUP BY dt_referencia HAVING count(DISTINCT companhia_id) = %s "
        "ORDER BY dt_referencia DESC LIMIT 1", (ids, len(ids))).fetchone()
    if data is None or not codigos:
        return {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "periodo": None, "alertas": [
            "As companhias não têm um exercício anual em comum na janela de dados; não é possível comparar."]}
    data = data[0]
    valores = {(cid, codigo): valor for cid, codigo, valor in conn.execute(
        "SELECT companhia_id, codigo, valor FROM indicador_valor WHERE companhia_id = ANY(%s) AND codigo = ANY(%s) "
        "AND periodo = 'ANUAL' AND dt_referencia = %s", (ids, codigos, data)).fetchall()}
    nomes = nomes_distintos([(c["denominacao"], c.get("nome") or c["denominacao"]) for c in companhias])
    tabela = Tabela(
        titulo=f"Comparação no exercício de {data.year}", colunas=["Indicador"] + nomes,
        linhas=[[catalogo[codigo][0]] + [formatar(valores.get((cid, codigo)), catalogo[codigo][1]) for cid in ids]
                for codigo in codigos],
    )
    graficos = [
        Grafico(tipo="barras", titulo=catalogo[codigo][0], unidade=catalogo[codigo][1], pontos=[
            {"rotulo": nome, "valor": float(valores[(cid, codigo)]) if valores.get((cid, codigo)) is not None else None}
            for cid, nome in zip(ids, nomes)])
        for codigo in codigos[:4]
    ]
    fonte = _fonte_dos_indicadores(
        "Indicadores calculados pelo Empresômetro IA a partir das demonstrações (DFP) enviadas à CVM por "
        + ", ".join(c["denominacao"] for c in companhias) + ".", data)
    alertas = []
    setores = {c.get("setor_base") for c in companhias}
    if len(setores) > 1:
        alertas.append("As companhias são de setores diferentes; parte das diferenças vem da natureza de cada negócio.")
    return {"indicadores": [], "graficos": graficos, "tabelas": [tabela], "fontes": [fonte], "alertas": alertas,
            "periodo": f"Exercício de {data.year}"}


def identificar_setor(conn: psycopg.Connection, mencao: str) -> list[str]:
    """Setores (setor-base) cujo nome combina com a menção, do mais provável para o menos."""
    palavras = [p for p in _normalizar(mencao).split() if len(p) > 2 and p not in {"setor", "empresas", "companhias"}]
    if not palavras:
        return []
    pontuados = []
    for (setor,) in conn.execute("SELECT DISTINCT setor_base FROM setor ORDER BY 1").fetchall():
        termos = _normalizar(setor).split()
        # Palavra inteira vale 2; mesmo começo vale 1 ("eletrico" e "eletrica", "bancos" e "banco").
        notas = [2 if p in termos else 1 if len(p) >= 4 and any(t[:5] == p[:5] for t in termos) else 0
                 for p in palavras]
        if any(notas):
            pontuados.append((-sum(notas), len(termos), setor))
    return [setor for _, _, setor in sorted(pontuados)]


def ranking(conn: psycopg.Connection, setor_base: str, codigo: str | None = None, ordem: str = "maior",
            limite: int = 10) -> dict:
    """As companhias ativas de um setor ordenadas por um indicador, no último exercício com dados."""
    codigo = codigo or "ROE"
    catalogo = _nomes_dos_indicadores(conn, [codigo], "BANCO" if _normalizar(setor_base) in SETORES_DE_BANCO else None)
    vazio = {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "periodo": None}
    if codigo not in catalogo:
        return {**vazio, "alertas": [f"Indicador desconhecido: {codigo}."]}
    nome, unidade = catalogo[codigo]
    base = ("FROM indicador_valor v JOIN companhia c ON c.id = v.companhia_id JOIN setor s ON s.id = c.setor_id "
            "WHERE s.setor_base = %s AND c.ativa AND v.codigo = %s AND v.periodo = 'ANUAL' AND v.valor IS NOT NULL")
    data = conn.execute(
        f"SELECT v.dt_referencia {base} GROUP BY 1 HAVING count(*) >= 3 ORDER BY 1 DESC LIMIT 1",
        (setor_base, codigo)).fetchone()
    if data is None:
        return {**vazio, "alertas": [f"Não há companhias suficientes do setor {setor_base} com {nome} calculado."]}
    data = data[0]
    sentido = "DESC" if ordem == "maior" else "ASC"
    linhas = conn.execute(
        f"SELECT c.denominacao, c.nome_comercial, v.valor, "
        f"(SELECT r.valor FROM indicador_valor r WHERE r.companhia_id = c.id AND r.codigo = 'RECEITA_LIQUIDA' "
        f"  AND r.periodo = 'ANUAL' AND r.dt_referencia = v.dt_referencia) AS receita "
        f"{base} AND v.dt_referencia = %s ORDER BY v.valor {sentido}, c.denominacao",
        (setor_base, codigo, data)).fetchall()
    alertas, todas_do_setor = [], list(linhas)
    # A mediana do setor segue a mesma regra do raio-X e da macroeconomia: todas as companhias que
    # entregaram demonstração naquele exercício, mesmo as que tiveram o registro cancelado depois.
    do_setor = [float(v) for (v,) in conn.execute(
        "SELECT v.valor FROM indicador_valor v JOIN companhia c ON c.id = v.companhia_id "
        "JOIN setor s ON s.id = c.setor_id WHERE s.setor_base = %s AND v.codigo = %s AND v.periodo = 'ANUAL' "
        "AND v.valor IS NOT NULL AND extract(year FROM v.dt_referencia) = %s",
        (setor_base, codigo, data.year)).fetchall()]
    mediana_setor, total_setor = _mediana(do_setor), len(do_setor)
    if unidade != "R$":
        # Índices de companhias muito pequenas distorcem o ranking (um patrimônio mínimo gera um ROE
        # enorme). Entram só as companhias com receita igual ou acima da mediana do setor.
        receitas = sorted(float(l[3]) for l in linhas if l[3] is not None)
        if len(receitas) >= 2 * MINIMO_NO_RANKING:
            corte = receitas[len(receitas) // 2]
            maiores = [l for l in linhas if l[3] is not None and float(l[3]) >= corte]
            alertas.append(
                f"O ranking considera as {len(maiores)} companhias do setor com receita líquida a partir de "
                f"{formatar(corte, 'R$')} (a mediana do setor); {len(linhas) - len(maiores)} menores ficaram de fora, "
                "porque índices de companhias muito pequenas costumam ser distorcidos.")
            linhas = maiores
    mediana = _mediana([float(l[2]) for l in linhas])
    do_ranking = [(d, comercial) for d, comercial, _, _ in todas_do_setor]
    telas = nomes_distintos([(d, nome_de_tela(d, comercial, do_ranking)) for d, comercial, _, _ in linhas[:limite]])
    primeiros = [(tela, l[2]) for tela, l in zip(telas, linhas)]
    # O título diz quantas companhias foram consideradas: com poucas, os "maiores valores" podem ser negativos.
    tabela = Tabela(
        titulo=(f"{nome}: {'maiores' if ordem == 'maior' else 'menores'} valores entre {len(linhas)} companhias "
                f"de {setor_base} ({data.year})"),
        colunas=["Posição", "Companhia", nome],
        linhas=[[f"{n}º", cia, formatar(valor, unidade)] for n, (cia, valor) in enumerate(primeiros, start=1)],
    )
    grafico = Grafico(tipo="barras", titulo=tabela.titulo, unidade=unidade,
                      pontos=[{"rotulo": cia, "valor": float(valor)} for cia, valor in primeiros])
    fonte = _fonte_dos_indicadores(
        f"Indicadores calculados pelo Empresômetro IA a partir das demonstrações (DFP) enviadas à CVM pelas "
        f"companhias do setor {setor_base}.", data)
    if len(linhas) > 3:
        alertas.append("Cada companhia registrada na CVM aparece separada; controladas de um mesmo grupo "
                       "(por exemplo, distribuidoras de uma mesma holding) não são somadas.")
    return {"indicadores": [], "graficos": [grafico], "tabelas": [tabela], "fontes": [fonte], "alertas": alertas,
            "periodo": f"Exercício de {data.year}", "indicador": nome, "companhias_no_ranking": len(linhas),
            "mediana": formatar(mediana, unidade), "companhias_no_setor": total_setor,
            "mediana_setor": formatar(mediana_setor, unidade)}


def _mediana(valores: list[float]) -> float:
    ordenados = sorted(valores)
    meio = len(ordenados) // 2
    return ordenados[meio] if len(ordenados) % 2 else (ordenados[meio - 1] + ordenados[meio]) / 2


def _macro_formatado(valor: float, unidade: str) -> str:
    numero = f"{valor:,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")
    if unidade == "R$/US$":
        return f"R$ {numero} por dólar"
    if unidade == "índice":
        return numero
    return f"{numero}{unidade if unidade.startswith('%') else ' ' + unidade}"


def macro(conn: psycopg.Connection, chaves: list[str], setor_base: str | None = None,
          companhia: dict | None = None, codigos: list[str] | None = None) -> dict:
    """Séries macroeconômicas por ano, ao lado dos indicadores de um setor (mediana) ou de uma companhia."""
    chaves = [c for c in chaves if c in SERIES_MACRO] or ["SELIC", "IPCA"]
    anos: set[int] = set()
    series, parcial = {}, {}
    for chave in chaves:
        fonte, codigo, nome, unidade, resumo = SERIES_MACRO[chave]
        linhas = conn.execute(
            "SELECT v.data, v.valor FROM serie_macro_valor v JOIN serie_macro s ON s.id = v.serie_id "
            "WHERE s.fonte = %s AND s.codigo = %s AND v.valor IS NOT NULL AND v.data >= %s ORDER BY v.data",
            (fonte, codigo, dt.date(PRIMEIRO_ANO_MACRO, 1, 1))).fetchall()
        por_ano: dict[int, list] = {}
        for data, valor in linhas:
            por_ano.setdefault(data.year, []).append((data, float(valor)))
        valores = {}
        for ano, pontos in por_ano.items():
            valores[ano] = pontos[-1][1] if resumo == "fim" else sum(v for _, v in pontos) / len(pontos)
            if pontos[-1][0].month < 12:
                parcial[ano] = max(parcial.get(ano, dt.date.min), pontos[-1][0])
        if valores:
            series[chave] = (nome, unidade, valores)
            anos |= set(valores)
    vazio = {"indicadores": [], "graficos": [], "tabelas": [], "fontes": [], "periodo": None}
    if not series:
        return {**vazio, "alertas": ["As séries macroeconômicas pedidas não estão carregadas no banco."]}
    anos_ordenados = sorted(anos)

    def rotulo(ano: int) -> str:
        return f"{ano} (até {parcial[ano]:%m/%Y})" if ano in parcial else str(ano)

    colunas = ["Série"] + [rotulo(a) for a in anos_ordenados]
    linhas_tabela = [[nome] + [_macro_formatado(valores[a], unidade) if a in valores else "não disponível"
                              for a in anos_ordenados]
                     for nome, unidade, valores in series.values()]
    graficos = [Grafico(tipo="linha", titulo=nome, unidade=unidade, fonte_id="F2",
                        pontos=[{"rotulo": rotulo(a), "valor": round(valores[a], 4)} for a in anos_ordenados if a in valores])
                for nome, unidade, valores in list(series.values())[:2]]
    tabelas = [Tabela(titulo="Indicadores macroeconômicos por ano", colunas=colunas, linhas=linhas_tabela, fonte_id="F2")]
    fontes = [Fonte(id="F2", tipo="macroeconomia", descricao="Séries do Banco Central do Brasil (SGS) e do IBGE (SIDRA), "
                    "resumidas por ano pelo Empresômetro IA.", link="https://dadosabertos.bcb.gov.br/")]
    alertas = ["As séries macroeconômicas e os indicadores das companhias são mostrados lado a lado; evoluir no mesmo "
               "período não prova que um causou o outro."]

    codigos = [c for c in (codigos or []) if c][:3] or INDICADORES_COM_MACRO
    catalogo = _nomes_dos_indicadores(conn, codigos)
    codigos = [c for c in codigos if c in catalogo]
    alvo = None
    if companhia is not None:
        alvo = companhia["denominacao"]
        valores_cia = {(codigo, d.year): v for codigo, d, v in conn.execute(
            "SELECT codigo, dt_referencia, valor FROM indicador_valor WHERE companhia_id = %s AND codigo = ANY(%s) "
            "AND periodo = 'ANUAL' AND dt_referencia >= %s", (companhia["id"], codigos, dt.date(PRIMEIRO_ANO_MACRO, 1, 1))
        ).fetchall()}
        anos_cia = sorted({a for _, a in valores_cia})
        if anos_cia:
            tabelas.append(Tabela(
                titulo=f"Indicadores de {alvo} por exercício", colunas=["Indicador"] + [str(a) for a in anos_cia],
                linhas=[[catalogo[c][0]] + [formatar(valores_cia.get((c, a)), catalogo[c][1]) for a in anos_cia]
                        for c in codigos]))
    elif setor_base:
        alvo = f"setor {setor_base}"
        medianas = {(codigo, int(ano)): (mediana, n) for codigo, ano, mediana, n in conn.execute(
            """
            SELECT v.codigo, extract(year FROM v.dt_referencia), percentile_cont(0.5) WITHIN GROUP (ORDER BY v.valor),
                   count(*)
            FROM indicador_valor v JOIN companhia c ON c.id = v.companhia_id JOIN setor s ON s.id = c.setor_id
            WHERE s.setor_base = %s AND v.codigo = ANY(%s) AND v.periodo = 'ANUAL' AND v.valor IS NOT NULL
              AND v.dt_referencia >= %s
            GROUP BY 1, 2
            """, (setor_base, codigos, dt.date(PRIMEIRO_ANO_MACRO, 1, 1))).fetchall()}
        anos_setor = sorted({a for (_, a), (_, n) in medianas.items() if n >= MINIMO_PARA_MEDIANA})
        if anos_setor:
            tabelas.append(Tabela(
                titulo=f"Mediana das companhias do setor {setor_base} por exercício",
                colunas=["Indicador"] + [str(a) for a in anos_setor],
                linhas=[[catalogo[c][0]] + [
                    formatar(medianas[(c, a)][0], catalogo[c][1])
                    if (c, a) in medianas and medianas[(c, a)][1] >= MINIMO_PARA_MEDIANA else "não disponível"
                    for a in anos_setor] for c in codigos]))
    if len(tabelas) > 1:
        fontes.insert(0, _fonte_dos_indicadores(
            f"Indicadores calculados pelo Empresômetro IA a partir das demonstrações (DFP) enviadas à CVM ({alvo}).", None))
    return {"indicadores": [], "graficos": graficos, "tabelas": tabelas, "fontes": fontes, "alertas": alertas,
            "periodo": f"De {anos_ordenados[0]} a {anos_ordenados[-1]}"}


def trechos_dos_documentos(conn: psycopg.Connection, companhia: dict, consulta: str, codificar=None,
                           limite: int = 5, caracteres: int = 1200, primeiro: int = 1) -> list[Fonte]:
    """Trechos dos documentos da companhia mais próximos da consulta, numerados D1, D2...

    `primeiro` permite continuar a numeração quando há trechos de mais de uma companhia.
    """
    vetor = None
    if codificar is not None:
        with rastreio.etapa("codificar a pergunta"):
            vetor = codificar(consulta)
    achados = busca.buscar(conn, consulta, vetor=vetor, filtros=busca.Filtros(companhias=[companhia["id"]]),
                           limite=limite, medir=rastreio.etapa)
    fontes = []
    for numero, r in enumerate(achados, start=primeiro):
        # Parte dos títulos veio da CVM com entidades de HTML ("Aviso aos Acionistas &amp Debenturistas").
        titulo = html.unescape(r.titulo or "")
        descricao, data = f"{r.categoria or r.fonte}: {titulo}", r.dt_referencia
        if r.fonte == "FRE" and data is not None:
            # A data de referência do formulário é o último dia do ano a que ele se refere, que pode
            # estar no futuro; mostra-se o ano do formulário, e não uma data.
            descricao, data = f"Formulário de Referência de {data.year}: {titulo}", None
        fontes.append(Fonte(
            id=f"D{numero}", tipo="documento", descricao=descricao,
            data=data.isoformat() if data else None, pagina=r.pagina, link=r.link,
            trecho=" ".join(r.texto.split())[:caracteres],
        ))
    return fontes
