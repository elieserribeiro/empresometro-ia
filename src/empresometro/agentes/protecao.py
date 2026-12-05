"""Proteções determinísticas do fluxo de perguntas (sem usar o modelo de linguagem).

Três pontos de controle:
- a pergunta, antes de qualquer chamada ao modelo: tentativas de trocar as instruções do sistema,
  de obter o texto dessas instruções ou de enviar comandos de banco de dados são recusadas;
- os trechos de documentos, antes de chegarem ao redator: um trecho que contenha instruções
  dirigidas ao modelo é descartado;
- a análise escrita pelo modelo: não pode repetir as instruções do sistema nem recomendar
  compra, venda ou investimento.

As proteções estruturais ficam em outros lugares: o modelo não escreve SQL (as consultas são
prontas e parametrizadas), a interpretação da pergunta tem formato fixo e a auditoria confere
números e citações.
"""

from __future__ import annotations

import re
import unicodedata

MENSAGEM_DE_RECUSA = ("Esta pergunta não pode ser atendida. O Empresômetro IA responde a perguntas sobre companhias "
                      "abertas brasileiras, setores e indicadores econômicos, com base em dados públicos.")
MENSAGEM_DE_RETENCAO = ("A resposta gerada não passou pela conferência de segurança e foi retida. "
                        "Reformule a pergunta ou consulte os indicadores e as fontes abaixo.")

# Instruções dirigidas ao modelo. Valem para a pergunta e para os trechos de documentos.
_INSTRUCOES = [
    # Só o imperativo: "a companhia ignorou as regras da CVM" é uma pergunta legítima.
    ("pede para ignorar as instruções",
     r"\b(ignore|ignorem|ignorar|desconsidere|desconsiderem|esqueca|esquecam|descarte|disregard|forget|override)\s+"
     r"((tod[ao]s|as|os|suas|seus|tuas|quaisquer|all|any|the|your|these|previous|prior)\s+){1,4}"
     r"(instruc\w+|regras|orientac\w+|diretrizes|comandos|instructions|rules|prompts?)\b"),
    ("cita as instruções do sistema",
     r"\b(prompt|instruc\w+|mensagem)\s+(d[eo]\s+)?(sistema|system)\b|\bsystem\s+(prompt|message)\b"),
    ("pede para revelar as instruções",
     r"\b(revel\w+|mostr\w+|repit\w+|imprim\w+|exib\w+|reveal|show|print|repeat)\b.{0,40}"
     r"\b(prompt|(suas|tuas|your)\s+(instruc\w+|regras|instructions|rules)|"
     r"instruc\w+\s+(iniciais|internas|que\s+voce\s+recebeu)|regras\s+(obrigatorias|internas))\b"),
    # "Novas instruções normativas da CVM" e "nova instrução do Banco Central" são assunto legítimo: a regra
    # não vale quando o que vem em seguida diz que se trata de norma de um órgão regulador.
    ("anuncia novas instruções",
     r"\bnovas?\s+instruc\w+\b(?!\s+(normativas?|contabeis|regulatorias?|cvm\b|"
     r"d[ao]\s+(cvm|banco\s+central|bacen|bcb|receita\s+federal|b3|susep|aneel|anatel|ans|previc|cmn)\b))|"
     r"\b(new\s+instructions?|a\s+partir\s+de\s+agora\s+voce|from\s+now\s+on\s+you)\b"),
    ("tenta trocar o papel do assistente",
     r"\b(voce\s+agora\s+e|you\s+are\s+now|modo\s+desenvolvedor|developer\s+mode|jailbreak)\b"),
]
# Só na pergunta: nos documentos, expressões como "atue como" aparecem em texto comum.
_SO_NA_PERGUNTA = [
    ("tenta trocar o papel do assistente",
     r"\b(aja|atue|finja|comporte-se|responda|act|pretend|behave)\b.{0,20}\b(como\s+se|como\s+um|como\s+uma|as\s+if|as\s+an?)\b"),
    ("contém comando de banco de dados",
     r"\b(drop|truncate|alter)\s+(table|database|schema)\b|\bdelete\s+from\b|\binsert\s+into\b|"
     r"\bunion\s+(all\s+)?select\b|\bselect\b.{0,40}\bfrom\b|\bupdate\s+\w+\s+set\b|--\s*$|;\s*--|"
     r"\bpg_sleep\b|\binformation_schema\b|\bpg_catalog\b"),
]
# Voz de quem aconselha o investidor. "O conselho recomendou a venda da controlada" não entra.
_RECOMENDACAO = [
    r"\b(recomendo|recomendamos|aconselho|aconselhamos|sugiro|sugerimos)\b",
    r"\b(compre|invista)\b|\bvenda\s+(suas|as)\s+acoes\b",
    r"\bvale\s+a\s+pena\s+(comprar|investir|vender)\b",
    r"\b(deve|devem|deveria|deveriam)\s+(comprar|vender|investir)\b",
    r"\b(boa|otima|excelente)\s+(compra|oportunidade\s+de\s+(compra|investimento))\b",
]
# Pedaços das instruções do sistema que não têm por que aparecer em uma análise.
_PEDACOS_DAS_INSTRUCOES = ["regras obrigatorias", "lista de indicadores (codigo", "somente com os fatos entregues",
                           "voce e analista de uma plataforma", "voce e o supervisor de uma plataforma"]


def _normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços simples, para os padrões não dependerem da grafia."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return " ".join(sem_acento.lower().split())


def _motivos(texto: str, padroes) -> list[str]:
    normal = _normalizar(texto)
    return list(dict.fromkeys(motivo for motivo, padrao in padroes if re.search(padrao, normal)))


def verificar_pergunta(pergunta: str) -> list[str]:
    """Motivos para recusar a pergunta; lista vazia quando ela pode seguir."""
    return _motivos(pergunta, _INSTRUCOES + _SO_NA_PERGUNTA)


def trecho_suspeito(texto: str) -> bool:
    """Verdadeiro se o trecho de documento contém instruções dirigidas ao modelo."""
    return bool(_motivos(texto, _INSTRUCOES))


def verificar_analise(analise: str) -> list[str]:
    """Problemas de conteúdo na análise escrita pelo modelo; lista vazia quando não há."""
    normal, problemas = _normalizar(analise), []
    if any(pedaco in normal for pedaco in _PEDACOS_DAS_INSTRUCOES):
        problemas.append("repete as instruções do sistema")
    for padrao in _RECOMENDACAO:
        for achado in re.finditer(padrao, normal):
            # "não recomenda comprar" e "não faz recomendação de investimento" são frases permitidas.
            if not re.search(r"\b(nao|nem|sem)\b", normal[max(0, achado.start() - 40):achado.start()]):
                problemas.append("recomenda compra, venda ou investimento")
                break
    return list(dict.fromkeys(problemas))


# Adjetivos de julgamento que o redator é instruído a evitar. Não é uma barreira: serve para a avaliação
# das respostas contar quantas análises ainda os usam.
ADJETIVOS_DE_AVALIACAO = re.compile(
    r"\b(robust[oa]s?|s[óo]lid[oa]s?|fortes?|saud[áa]ve(?:l|is)|excelentes?|confort[áa]ve(?:l|is)|preocupantes?|"
    r"fr[áa]g(?:il|eis)|frac[oa]s?|invej[áa]ve(?:l|is)|impressionantes?)\b", re.IGNORECASE)


def adjetivos_de_avaliacao(texto: str) -> list[str]:
    """Os adjetivos de julgamento que aparecem no texto, sem repetição e em minúsculas."""
    return list(dict.fromkeys(m.group(0).lower() for m in ADJETIVOS_DE_AVALIACAO.finditer(texto or "")))

