# Avaliação da recuperação no piloto documental

Gerado em 29/11/2026 13:27. 60 perguntas de referência; a busca acerta quando ao menos
um documento que responde à pergunta aparece entre os primeiros trechos devolvidos.

Parâmetros: configurações = 10; filtro por companhia = sim; trechos quase iguais = agrupados pelo texto inteiro, preferindo o ano citado na pergunta.

## Resultado por configuração

| Configuração | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | Tempo por pergunta |
|---|---|---|---|---|---|---|
| Por palavras | 32% | 47% | 53% | 77% | 0,44 | 0,09 s |
| Por significado | 43% | 65% | 68% | 78% | 0,55 | 0,22 s |
| Híbrida (20 candidatos, constante 10) | 37% | 62% | 73% | 83% | 0,52 | 0,31 s |
| Híbrida (20 candidatos, constante 10, significado ×2) | 40% | 68% | 75% | 85% | 0,55 | 0,31 s |
| Híbrida (20 candidatos, constante 60) | 38% | 63% | 73% | 83% | 0,53 | 0,31 s |
| Híbrida (20 candidatos, constante 60, significado ×2) | 38% | 65% | 75% | 83% | 0,54 | 0,31 s |
| Híbrida (60 candidatos, constante 10) | 38% | 62% | 73% | 82% | 0,53 | 0,31 s |
| **Híbrida (60 candidatos, constante 10, significado ×2)** | 43% | 67% | 75% | 80% | 0,56 | 0,31 s |
| Híbrida (60 candidatos, constante 60) | 40% | 62% | 70% | 78% | 0,53 | 0,31 s |
| Híbrida (60 candidatos, constante 60, significado ×2) | 38% | 63% | 72% | 82% | 0,52 | 0,31 s |

Meta: Recall@5 de 85%. A melhor configuração (Híbrida (60 candidatos, constante 10, significado ×2), 75%) não atinge a meta.

Com 60 perguntas, cada pergunta vale 1.7 pontos percentuais. Diferenças de um ou dois acertos
entre configurações podem ser acaso; a escolha deve preferir a regulagem mais simples entre as empatadas.

## Recall@5 por tipo de pergunta

| Configuração | evento (30) | parecer (10) | tema (20) |
|---|---|---|---|
| Por palavras | 47% | 70% | 55% |
| Por significado | 77% | 50% | 65% |
| Híbrida (20 candidatos, constante 10) | 80% | 70% | 65% |
| Híbrida (20 candidatos, constante 10, significado ×2) | 80% | 70% | 70% |
| Híbrida (20 candidatos, constante 60) | 80% | 80% | 60% |
| Híbrida (20 candidatos, constante 60, significado ×2) | 80% | 80% | 65% |
| Híbrida (60 candidatos, constante 10) | 83% | 70% | 60% |
| Híbrida (60 candidatos, constante 10, significado ×2) | 80% | 70% | 70% |
| Híbrida (60 candidatos, constante 60) | 80% | 70% | 55% |
| Híbrida (60 candidatos, constante 60, significado ×2) | 77% | 80% | 60% |

## Perguntas em que a melhor configuração errou (15)

**P07 — CIA SANEAMENTO BÁSICO ESTADO SÃO PAULO** (evento): Como foi conduzido o processo de privatização da Sabesp?
- Considera correto: fatos e comunicados com “desestatiza” no título
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: 8, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2025-12-19 Apresentação Institucional - Dezembro 2025; 2024-09-25 Eleição do Diretor-Presidente; 2025-12-31 2. Comentários dos diretores / Condicoes financeiras patrimo

**P11 — COMPANHIA BRASILEIRA DE DISTRIBUIÇÃO** (tema): Quais processos judiciais relevantes o GPA enfrenta?
- Considera correto: Formulário de Referência, seção “Processos nao sigilosos” ou “Contingencias relevantes” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: 7, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2026-07-17 Notícia Veiculada na Mídia; 2026-03-10 Celebração de acordo para apresentação de plano de recuperaç; 2026-11-19 Plano Especial de Pagamento Trabalhista - PEPT

**P15 — COSAN S.A.** (evento): A Cosan comprou ou vendeu participação na Vale?
- Considera correto: fatos e comunicados com a palavra “Vale” no título
- Posição do primeiro documento correto: Por palavras: 5, Por significado: 5, Híbrida (60 candidatos, constante 10, significado ×2): 7
- Primeiros resultados: 2025-12-31 2. Comentários dos diretores / Efeitos relevantes df; 2023-12-31 2. Comentários dos diretores / Efeitos relevantes df; 2025-12-31 2. Comentários dos diretores / Efeitos relevantes df

**P17 — EMBRAER S.A.** (tema): Como a variação do câmbio afeta os resultados da Embraer?
- Considera correto: Formulário de Referência, seção “Descricao riscos mercado” ou “Descricao fatores risco” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2023-12-31 2. Comentários dos diretores / Resultados oper financeiros; 2026-12-31 2. Comentários dos diretores / Resultados oper financeiros; 2024-12-31 2. Comentários dos diretores / Resultados oper financeiros

**P21 — GERDAU S.A.** (parecer): Qual foi a opinião do conselho fiscal da Gerdau sobre as contas de 2024?
- Considera correto: “Parecer do Conselho Fiscal ou Órgão Equivalente” da DFP de 2024
- Posição do primeiro documento correto: Por palavras: 8, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): 6
- Primeiros resultados: 2023-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2023; 2026-10-22 S&ampP Global Ratings revisa perspectiva de rating para posi; 2026-10-22 S&ampP Global Ratings revisa perspectiva de rating para posi

**P23 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (tema): Como a diretoria avalia o endividamento e a situação financeira da Casas Bahia?
- Considera correto: Formulário de Referência, seção “Condicoes financeiras patrimoniais” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2025-12-31 Declaração dos Diretores sobre as Demonstrações Financeiras ; 2025-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2026-03-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe

**P24 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (parecer): O auditor da Casas Bahia fez ressalva ou alerta sobre continuidade nas demonstrações de 2025?
- Considera correto: “Relatório do Auditor Independente” da DFP de 2025
- Posição do primeiro documento correto: Por palavras: 2, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2024-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2024; 2025-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2023-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2023

**P29 — ITAÚ UNIBANCO HOLDING S.A.** (tema): Quais projeções o Itaú divulga ao mercado e com quais premissas?
- Considera correto: Formulário de Referência, seção “Projecoes divulgadas premissas” ou “Acompanhamento projecoes” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: 3, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2025-02-05 Projeções 2025; 2026-02-04 Projeções 2026; 2025-02-05 Projeções 2025

**P34 — LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL** (evento): A Light chegou a um acordo com os credores dos títulos emitidos no exterior?
- Considera correto: fatos e comunicados com “bondholders” no título
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2026-12-31 1. Atividades do emissor / Outras info relevantes; 2025-12-31 1. Atividades do emissor / Outras info relevantes; 2024-12-31 1. Atividades do emissor / Outras info relevantes

**P36 — LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL** (parecer): O auditor da Light registrou incerteza sobre a continuidade operacional nas demonstrações de 2023?
- Considera correto: “Relatório do Auditor Independente” da DFP de 2023
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2023-12-31 Parecer ou Relatório Resumido, se houver, do Comitê de Audit; 2023-12-31 Parecer ou Relatório Resumido, se houver, do Comitê de Audit; 2024-12-31 2. Comentários dos diretores / Mudancas praticas contabeis

**P38 — NEOENERGIA S.A** (tema): Quais são os segmentos de negócio da Neoenergia?
- Considera correto: Formulário de Referência, seção “Info segmentos operacionais” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2025-12-31 2. Comentários dos diretores / Plano negocios; 2026-12-31 1. Atividades do emissor / Historico emissor; 2023-03-31 Factbook Neoenergia 2023

**P41 — PETRÓLEO BRASILEIRO S.A. - PETROBRAS** (tema): Como a Petrobras define a distribuição de dividendos aos acionistas?
- Considera correto: Formulário de Referência, seção “Destinacao resultados” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: 7, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2023-08-03 Petrobras sobre remuneração aos acionistas; 2022-07-28 Petrobras sobre remuneração aos acionistas; 2022-11-18 Petrobras sobre a forma de distribuição da remuneração aos a

**P43 — REDE D'OR SÃO LUIZ S.A.** (evento): Como foi a combinação de negócios da Rede D'Or com a SulAmérica?
- Considera correto: fatos e comunicados com “sulamérica” no título
- Posição do primeiro documento correto: Por palavras: 1, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): 8
- Primeiros resultados: 2022-07-08 Notícia divulgada na mídia; 2026-12-31 1. Atividades do emissor / Atividades emissor controladas; 2025-12-31 1. Atividades do emissor / Atividades emissor controladas

**P49 — TELEFÔNICA BRASIL S.A.** (evento): Como a Vivo comprou parte da operação móvel da Oi?
- Considera correto: fatos e comunicados com a palavra “Oi” no título
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: 9, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2023-12-31 6. Controle e grupo econômico / Outras inf relev; 2021-02-24 Apresentação de Resultados 4T20; 2026-12-31 6. Controle e grupo econômico / Outras inf relev

**P51 — TELEFÔNICA BRASIL S.A.** (evento): O que muda com a adaptação das concessões de telefonia fixa para autorização?
- Considera correto: fatos e comunicados com “stfc” no título
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (60 candidatos, constante 10, significado ×2): fora dos 10
- Primeiros resultados: 2023-12-31 4. Fatores de risco / Descricao fatores risco; 2025-12-31 1. Atividades do emissor / Efeitos regulacao estatal; 2024-12-31 1. Atividades do emissor / Efeitos regulacao estatal

