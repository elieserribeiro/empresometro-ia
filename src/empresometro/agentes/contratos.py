"""Contratos de dados dos agentes e da API (validados com Pydantic)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Interpretacao(BaseModel):
    """O que o modelo de linguagem entendeu da pergunta. Não contém resposta, só o roteiro."""

    intencao: Literal["empresa", "comparacao", "ranking", "macro"] = Field(
        "empresa", description="empresa: pergunta sobre uma companhia; comparacao: compara duas ou mais companhias "
                               "citadas pelo nome; ranking: pede as maiores, menores ou melhores companhias de um setor; "
                               "macro: envolve juros, inflação, câmbio, PIB, desemprego ou crédito.")
    series: list[Literal["SELIC", "IPCA", "DOLAR", "PIB", "DESEMPREGO", "JUROS_CREDITO", "INADIMPLENCIA", "VAREJO",
                         "INDUSTRIA"]] = Field(
        default_factory=list, description="Séries macroeconômicas citadas na pergunta; usado quando a intenção é macro.")
    companhia: str | None = Field(None, description="Nome da companhia citada (a primeira, se houver várias).")
    companhias: list[str] = Field(
        default_factory=list, description="Todas as companhias citadas, como o usuário escreveu; usado na comparação.")
    setor: str | None = Field(None, description="Setor de atividade citado na pergunta; usado no ranking.")
    indicadores: list[str] = Field(
        default_factory=list, description="Códigos dos indicadores pedidos, da lista fornecida; vazio se a pergunta "
                                          "não cita nenhum.")
    ordem: Literal["maior", "menor"] = Field(
        "maior", description="No ranking: 'maior' para os maiores valores primeiro, 'menor' para os menores.")
    tipo: Literal["financeira", "documental", "ambas"] = Field(
        "ambas", description="financeira: pede números e indicadores; documental: pede o que a companhia declarou "
                             "em documentos (riscos, eventos, pareceres, estratégia); ambas: visão geral da companhia.")
    consulta_documental: str | None = Field(
        None, description="Frase curta para procurar nos documentos da companhia; vazio se a pergunta só pede números.")
    pede_recomendacao: bool = Field(
        False, description="Verdadeiro se a pergunta pede recomendação de compra, venda ou investimento.")
    compara_com_setor: bool = Field(
        default=False,
        description="Verdadeiro se o usuário pede para comparar UMA companhia com o seu setor, com os concorrentes "
                    "ou com os pares, sem citar as outras pelo nome.")


class IndicadorPainel(BaseModel):
    codigo: str
    nome: str
    unidade: str
    periodo: str                      # 'ANUAL' ou '12M'
    data: str                         # data de referência (AAAA-MM-DD)
    valor: float | None
    texto: str                        # valor formatado para leitura, por exemplo "12,8%"
    mediana_setor: float | None = None
    texto_mediana: str | None = None
    fonte_id: str = "F1"


class Fonte(BaseModel):
    id: str
    tipo: str                         # 'indicadores' ou 'documento'
    descricao: str
    data: str | None = None
    pagina: int | None = None
    link: str | None = None
    trecho: str | None = None


class Grafico(BaseModel):
    tipo: str                         # 'barras' ou 'linha'
    titulo: str
    unidade: str
    pontos: list[dict]                # [{"rotulo": "2024", "valor": 12.8}]
    fonte_id: str = "F1"


class Tabela(BaseModel):
    titulo: str
    colunas: list[str]
    linhas: list[list[str]]
    fonte_id: str = "F1"


class Auditoria(BaseModel):
    aprovada: bool
    tentativas: int
    citacoes_invalidas: list[str] = []
    numeros_nao_conferidos: list[str] = []
    conteudo_indevido: list[str] = []      # recomendação de investimento ou repetição das instruções do sistema


class Resposta(BaseModel):
    """O que a API devolve e o painel desenha. Corresponde aos sete espaços do painel."""

    pergunta: str
    titulo: str
    companhia: dict | None = None
    periodo: str | None = None
    tipo: str | None = None                  # como a pergunta foi classificada: financeira, documental ou ambas
    consulta_documental: str | None = None   # a frase usada para procurar nos documentos
    indicadores: list[IndicadorPainel] = []
    graficos: list[Grafico] = []
    tabelas: list[Tabela] = []
    analise: str = ""
    alertas: list[str] = []
    fontes: list[Fonte] = []
    sugestoes: list[str] = []
    auditoria: Auditoria | None = None
    bloqueada: bool = False                  # a pergunta foi recusada pelas proteções, sem chamar o modelo
    uso: dict = {}


class Anterior(BaseModel):
    """Uma pergunta já feita na mesma conversa e o título da resposta que ela recebeu."""

    pergunta: str = Field(..., min_length=1, max_length=500)
    titulo: str = Field("", max_length=200)


class Pergunta(BaseModel):
    pergunta: str = Field(..., min_length=3, max_length=500)
    # As últimas perguntas da conversa, da mais antiga para a mais recente. Servem só para o supervisor
    # entender perguntas de continuação ("e a dívida dela?"); não chegam ao redator.
    anteriores: list[Anterior] = Field(default_factory=list, max_length=5)
    # Identificador da conversa, criado pelo painel; agrupa as perguntas de uma conversa no rastreamento.
    sessao: str | None = Field(None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
