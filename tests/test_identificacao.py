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
