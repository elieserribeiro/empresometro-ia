"""Identificação da companhia citada: nome exato, apelido e erro de digitação (sem banco)."""

from empresometro.agentes import ferramentas

# id, cd_cvm, denominação, nome comercial, ativa, situação, setor, setor-base, receita
CADASTRO = [
    (1, 9512, "PETRÓLEO BRASILEIRO S.A. - PETROBRAS", "PETROBRAS", True, "Fase Operacional", "Petróleo e Gás", "Petróleo e Gás", 5e11),
    (2, 20087, "EMBRAER S.A.", "EMBRAER", True, "Fase Operacional", "Máquinas", "Máquinas", 4e10),
    (3, 3980, "GERDAU S.A.", None, True, "Fase Operacional", "Metalurgia e Siderurgia", "Metalurgia e Siderurgia", 7e10),
    (4, 8656, "METALURGICA GERDAU S.A.", None, True, "Fase Operacional", "Emp. Adm. Part. - Metalurgia", "Metalurgia e Siderurgia", 7e10),
    (5, 1023, "BANCO DO BRASIL S.A.", None, True, "Fase Operacional", "Bancos", "Bancos", 3e11),
    (6, 23159, "BB SEGURIDADE PARTICIPAÇÕES S.A.", "BB SEGURIDADE", True, "Fase Operacional", "Seguradoras", "Seguradoras e Corretoras", 9e9),
    (7, 4170, "VALE S.A.", "VALE", True, "Fase Operacional", "Extração Mineral", "Extração Mineral", 2e11),
    (8, 17671, "TELEFÔNICA BRASIL S.A", "TELEFÔNICA BRASIL", True, "Fase Operacional", "Telecomunicações", "Telecomunicações", 5e10),
    (9, 22349, "AZZAS 2154 S.A.", None, True, "Fase Operacional", "Têxtil e Vestuário", "Têxtil e Vestuário", 1e10),
]


class Cadastro:
    def execute(self, *_):
        return self

    def fetchall(self):
        return CADASTRO


def achar(mencao):
    return ferramentas.identificar_companhia(Cadastro(), mencao)


def test_nome_escrito_certo_nao_usa_a_busca_aproximada():
    petrobras = achar("Petrobras")
    assert [c["cd_cvm"] for c in petrobras] == [9512] and "aproximada" not in petrobras[0]
    assert [c["cd_cvm"] for c in achar("Gerdau")] == [3980, 8656]          # a que não é holding vem primeiro
    assert [c["cd_cvm"] for c in achar("BB Seguridade")] == [23159]
    assert [c["cd_cvm"] for c in achar("Banco do Brasil")] == [1023]


def test_erro_de_digitacao_acha_o_nome_mais_parecido():
    for errado, certo in [("Petrobraz", 9512), ("Embrear", 20087), ("enbraer", 20087), ("gerdal", 3980),
                          ("Petrobrás S.A.", 9512), ("telefonica brazil", 17671)]:
        achadas = achar(errado)
        assert achadas and achadas[0]["cd_cvm"] == certo, errado
    assert achar("Petrobraz")[0]["aproximada"] == "Petrobraz"
    assert "aproximada" not in achar("Petrobrás S.A.")[0]                  # acento não é erro de digitação


def test_nome_inexistente_continua_sem_resposta():
    for mencao in ["Acme Brasil Participações", "Vali", "Xyzwq Mineração", "Oi", ""]:
        assert achar(mencao) == [], mencao


def test_apelidos_e_siglas():
    assert [c["cd_cvm"] for c in achar("BB")] == [1023]
    assert [c["cd_cvm"] for c in achar("o BB")] == [1023] and [c["cd_cvm"] for c in achar("as Embraer")] == [20087]
    assert achar("Vivo")[0]["cd_cvm"] == 17671 and achar("Arezzo")[0]["cd_cvm"] == 22349
    assert "aproximada" not in achar("BB")[0]


def test_aviso_de_nome_corrigido():
    from empresometro.agentes.grafo import _aviso_de_nome

    aviso = _aviso_de_nome(achar("Petrobraz")[0])
    assert aviso == ("Não encontrei “Petrobraz” no cadastro da CVM; a resposta considera "
                     "PETRÓLEO BRASILEIRO S.A. - PETROBRAS, o nome mais parecido.")


def test_nome_de_tela_sem_a_situacao_e_sem_sigla_de_grupo():
    assert ferramentas.sem_situacao("LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL") == "LIGHT S.A."
    assert ferramentas.sem_situacao("GRUPO CASAS BAHIA S.A. – em recuperação judicial") == "GRUPO CASAS BAHIA S.A."
    assert ferramentas.sem_situacao("BANCO X S.A. EM LIQUIDAÇÃO EXTRAJUDICIAL") == "BANCO X S.A."
    assert ferramentas.sem_situacao("EMBRAER S.A.") == "EMBRAER S.A."
    assert ferramentas.sem_situacao("EM RECUPERAÇÃO JUDICIAL") == "EM RECUPERAÇÃO JUDICIAL"     # nunca devolve vazio
    assert ferramentas.nome_de_tela("LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL", None) == "LIGHT S.A."
    assert ferramentas.nomes_distintos([("ALFA S.A. - EM RECUPERAÇÃO JUDICIAL", "Alfa"), ("ALFA ENERGIA S.A.", "Alfa")]) == [
        "ALFA S.A.", "ALFA ENERGIA S.A."]

    # A sigla de um grupo não serve de nome quando outra companhia do cadastro também a carrega.
    cadastro = [("COMPANHIA PAULISTA DE FORÇA E LUZ - CPFL", "CPFL"), ("CPFL ENERGIA S.A.", None),
                ("PETRÓLEO BRASILEIRO S.A. - PETROBRAS", "PETROBRAS"), ("VIBRA ENERGIA S/A", None)]
    assert ferramentas.nome_de_tela(*cadastro[0]) == "CPFL"                                   # sem o cadastro, não há como saber
    assert ferramentas.nome_de_tela(*cadastro[0], cadastro) == "COMPANHIA PAULISTA DE FORÇA E LUZ - CPFL"
    assert ferramentas.nome_de_tela(*cadastro[2], cadastro) == "PETROBRAS"
    # Na identificação, o cadastro inteiro entra na conta.
    grupo = CADASTRO + [
        (10, 3824, "COMPANHIA PAULISTA DE FORÇA E LUZ - CPFL", "CPFL", True, "Fase Operacional", "Energia", "Energia Elétrica", 2e10),
        (11, 18660, "CPFL ENERGIA S.A.", None, True, "Fase Operacional", "Emp. Adm. Part. - Energia", "Energia Elétrica", 4e10),
        (12, 19879, "LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL", None, True, "Em Recuperação Judicial", "Energia", "Energia Elétrica", 1e10)]

    class Maior(Cadastro):
        def fetchall(self):
            return grupo

    paulista = ferramentas.identificar_companhia(Maior(), "Companhia Paulista de Força e Luz")[0]
    assert paulista["cd_cvm"] == 3824 and paulista["nome"] == "COMPANHIA PAULISTA DE FORÇA E LUZ - CPFL"
    light = ferramentas.identificar_companhia(Maior(), "Light")[0]
    assert light["nome"] == "LIGHT S.A." and light["denominacao"].endswith("JUDICIAL")       # as fontes guardam o registro
    assert achar("Petrobras")[0]["nome"] == "PETROBRAS" and achar("Embraer")[0]["nome"] == "EMBRAER"


def test_receita_de_banco_tem_outro_nome():
    class Catalogo:
        def execute(self, *_):
            return self

        def fetchall(self):
            return [("RECEITA_LIQUIDA", "Receita líquida", "R$"), ("ROE", "ROE (retorno sobre o patrimônio)", "%")]

    codigos = ["RECEITA_LIQUIDA", "ROE"]
    assert ferramentas._nomes_dos_indicadores(Catalogo(), codigos)["RECEITA_LIQUIDA"][0] == "Receita líquida"
    banco = ferramentas._nomes_dos_indicadores(Catalogo(), codigos, "BANCO")
    assert banco["RECEITA_LIQUIDA"] == ("Receitas de intermediação", "R$") and banco["ROE"][0].startswith("ROE")
    assert ferramentas._nomes_dos_indicadores(Catalogo(), codigos, "SEGURADORA")["RECEITA_LIQUIDA"][0] == "Receita líquida"
