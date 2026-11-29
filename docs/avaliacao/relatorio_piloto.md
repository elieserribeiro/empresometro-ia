# Avaliação da recuperação no piloto documental

Gerado em 29/11/2026 13:12. 60 perguntas de referência; a busca acerta quando ao menos
um documento que responde à pergunta aparece entre os primeiros trechos devolvidos.

Parâmetros: candidatos por lista = 60; constante da fusão = 60; filtro por companhia = sim.

## Resultado por modo de busca

| Medida | Por palavras | Por significado | Híbrida |
|---|---|---|---|
| Recall@1 | 28% | 42% | 38% |
| Recall@3 | 45% | 65% | 62% |
| Recall@5 | 52% | 68% | 70% |
| Recall@10 | 77% | 83% | 78% |
| MRR@10 | 0,42 | 0,55 | 0,52 |
| Tempo médio por pergunta | 0,08 s | 0,23 s | 0,31 s |

Meta: Recall@5 de 85%. O melhor modo (Híbrida, 70%) não atinge a meta.

## Recall@5 por tipo de pergunta

| Tipo | Perguntas | Por palavras | Por significado | Híbrida |
|---|---|---|---|---|
| evento | 30 | 47% | 77% | 80% |
| parecer | 10 | 60% | 50% | 60% |
| tema | 20 | 55% | 65% | 60% |

## Perguntas em que a busca híbrida errou (18)

**P07 — CIA SANEAMENTO BÁSICO ESTADO SÃO PAULO** (evento): Como foi conduzido o processo de privatização da Sabesp?
- Considera correto: fatos e comunicados com “desestatiza” no título
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: 8, híbrida: fora dos 10
- Primeiros resultados: 2024-09-25 Eleição do Diretor-Presidente; 2025-12-19 Apresentação Institucional - Dezembro 2025; 2024-09-25 Eleição do Diretor-Presidente

**P08 — CIA SANEAMENTO BÁSICO ESTADO SÃO PAULO** (tema): Como a regulação do setor de saneamento afeta os negócios da Sabesp?
- Considera correto: Formulário de Referência, seção “Efeitos regulacao estatal” (qualquer ano)
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: 2, híbrida: fora dos 10
- Primeiros resultados: 2025-12-19 Apresentação Institucional - Dezembro 2025; 2024-06-24 Apresentação Roadshow; 2025-06-25 Apresentação Institucional de Junho de 2025

**P11 — COMPANHIA BRASILEIRA DE DISTRIBUIÇÃO** (tema): Quais processos judiciais relevantes o GPA enfrenta?
- Considera correto: Formulário de Referência, seção “Processos nao sigilosos” ou “Contingencias relevantes” (qualquer ano)
- Posição do primeiro documento correto: por palavras: 7, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2026-03-02 Pedido incidental de tutela cautelar - Arbitragem Casino; 2026-05-05 Notícia veiculada na mídia; 2023-06-26 Resposta Controlador - Fato relevante 26.06.23

**P14 — COSAN S.A.** (tema): Como é a estrutura do grupo econômico da Cosan e das suas controladas?
- Considera correto: Formulário de Referência, seção “Organograma acionistas grupo economico” ou “Atividades emissor controladas” (qualquer ano)
- Posição do primeiro documento correto: por palavras: 2, por significado: 3, híbrida: fora dos 10
- Primeiros resultados: 2023-12-31 5. Gerenciamento de riscos e controles internos / Programa i; 2026-03-11 Pedido de recuperação extrajudicial da Raízen; 2023-12-31 4. Fatores de risco / Descricao fatores risco

**P15 — COSAN S.A.** (evento): A Cosan comprou ou vendeu participação na Vale?
- Considera correto: fatos e comunicados com a palavra “Vale” no título
- Posição do primeiro documento correto: por palavras: 5, por significado: 5, híbrida: fora dos 10
- Primeiros resultados: 2025-12-31 2. Comentários dos diretores / Efeitos relevantes df; 2025-12-31 2. Comentários dos diretores / Efeitos relevantes df; 2024-09-30 Notícia divulgada na mídia

**P17 — EMBRAER S.A.** (tema): Como a variação do câmbio afeta os resultados da Embraer?
- Considera correto: Formulário de Referência, seção “Descricao riscos mercado” ou “Descricao fatores risco” (qualquer ano)
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: 10, híbrida: 10
- Primeiros resultados: 2023-12-31 2. Comentários dos diretores / Resultados oper financeiros; 2025-12-31 2. Comentários dos diretores / Resultados oper financeiros; 2026-12-31 2. Comentários dos diretores / Resultados oper financeiros

**P21 — GERDAU S.A.** (parecer): Qual foi a opinião do conselho fiscal da Gerdau sobre as contas de 2024?
- Considera correto: “Parecer do Conselho Fiscal ou Órgão Equivalente” da DFP de 2024
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2025-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2025; 2024-12-31 3. Projeções / Acompanhamento projecoes; 2024-12-31 8. Remuneração dos administradores / Percentual partes relac

**P23 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (tema): Como a diretoria avalia o endividamento e a situação financeira da Casas Bahia?
- Considera correto: Formulário de Referência, seção “Condicoes financeiras patrimoniais” (qualquer ano)
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2023-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2025-12-31 Declaração dos Diretores sobre as Demonstrações Financeiras ; 2023-12-31 Declaração dos Diretores sobre as Demonstrações Financeiras 

**P24 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (parecer): O auditor da Casas Bahia fez ressalva ou alerta sobre continuidade nas demonstrações de 2025?
- Considera correto: “Relatório do Auditor Independente” da DFP de 2025
- Posição do primeiro documento correto: por palavras: 2, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2024-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2024; 2025-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2025-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2025

**P30 — ITAÚ UNIBANCO HOLDING S.A.** (parecer): O que o comitê de auditoria do Itaú relatou sobre o exercício de 2025?
- Considera correto: “Relatório Resumido do Comitê de Auditoria” ou “Parecer ou Relatório Resumido, se houver, do Comitê de Auditoria” da DFP de 2025
- Posição do primeiro documento correto: por palavras: 4, por significado: 1, híbrida: 6
- Primeiros resultados: 2025-06-30 Relatório Resumido do Comitê de Auditoria (estatutário, prev; 2026-12-31 5. Gerenciamento de riscos e controles internos / Descricao ; 2024-12-31 Parecer ou Relatório Resumido, se houver, do Comitê de Audit

**P34 — LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL** (evento): A Light chegou a um acordo com os credores dos títulos emitidos no exterior?
- Considera correto: fatos e comunicados com “bondholders” no título
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2026-12-31 1. Atividades do emissor / Outras info relevantes; 2024-12-31 1. Atividades do emissor / Outras info relevantes; 2024-04-22 Acordo de Apoio à Reestruturação e Novo Plano Recuperação Ju

**P36 — LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL** (parecer): O auditor da Light registrou incerteza sobre a continuidade operacional nas demonstrações de 2023?
- Considera correto: “Relatório do Auditor Independente” da DFP de 2023
- Posição do primeiro documento correto: por palavras: 10, por significado: fora dos 10, híbrida: 9
- Primeiros resultados: 2024-12-31 2. Comentários dos diretores / Mudancas praticas contabeis; 2023-12-31 Parecer ou Relatório Resumido, se houver, do Comitê de Audit; 2024-12-31 2. Comentários dos diretores / Condicoes financeiras patrimo

**P38 — NEOENERGIA S.A** (tema): Quais são os segmentos de negócio da Neoenergia?
- Considera correto: Formulário de Referência, seção “Info segmentos operacionais” (qualquer ano)
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2025-12-31 2. Comentários dos diretores / Plano negocios; 2026-12-31 1. Atividades do emissor / Historico emissor; 2023-12-31 2. Comentários dos diretores / Plano negocios

**P41 — PETRÓLEO BRASILEIRO S.A. - PETROBRAS** (tema): Como a Petrobras define a distribuição de dividendos aos acionistas?
- Considera correto: Formulário de Referência, seção “Destinacao resultados” (qualquer ano)
- Posição do primeiro documento correto: por palavras: 7, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2023-08-03 Petrobras sobre remuneração aos acionistas; 2023-11-09 Petrobras sobre remuneração aos acionistas; 2022-11-18 Petrobras sobre a forma de distribuição da remuneração aos a

**P43 — REDE D'OR SÃO LUIZ S.A.** (evento): Como foi a combinação de negócios da Rede D'Or com a SulAmérica?
- Considera correto: fatos e comunicados com “sulamérica” no título
- Posição do primeiro documento correto: por palavras: 1, por significado: 10, híbrida: 6
- Primeiros resultados: 2022-07-08 Notícia divulgada na mídia; 2026-12-31 1. Atividades do emissor / Atividades emissor controladas; 2025-12-31 1. Atividades do emissor / Atividades emissor controladas

**P49 — TELEFÔNICA BRASIL S.A.** (evento): Como a Vivo comprou parte da operação móvel da Oi?
- Considera correto: fatos e comunicados com a palavra “Oi” no título
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: 9, híbrida: fora dos 10
- Primeiros resultados: 2023-12-31 6. Controle e grupo econômico / Outras inf relev; 2023-12-31 6. Controle e grupo econômico / Outras inf relev; 2026-12-31 6. Controle e grupo econômico / Outras inf relev

**P50 — TELEFÔNICA BRASIL S.A.** (tema): Como é a relação da Telefônica Brasil com os sindicatos?
- Considera correto: Formulário de Referência, seção “Relacao emissor sindicato” (qualquer ano)
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: 1, híbrida: 8
- Primeiros resultados: 2026-12-31 1. Atividades do emissor / Historico emissor; 2026-07-27 Política de Direitos Humanos; 2022-09-09 Esclarecimentos sobre questionamentos da B3

**P51 — TELEFÔNICA BRASIL S.A.** (evento): O que muda com a adaptação das concessões de telefonia fixa para autorização?
- Considera correto: fatos e comunicados com “stfc” no título
- Posição do primeiro documento correto: por palavras: fora dos 10, por significado: fora dos 10, híbrida: fora dos 10
- Primeiros resultados: 2026-12-31 1. Atividades do emissor / Efeitos regulacao estatal; 2025-12-31 1. Atividades do emissor / Efeitos regulacao estatal; 2023-12-31 4. Fatores de risco / Descricao fatores risco

