# Avaliação da recuperação no piloto documental

Gerado em 01/12/2026 07:04. 60 perguntas de referência; a busca acerta quando ao menos
um documento que responde à pergunta aparece entre os primeiros trechos devolvidos.

Parâmetros: configurações = 6; filtro por companhia = sim; trechos quase iguais = agrupados pelo texto inteiro, preferindo o ano citado na pergunta.

## Resultado por configuração

| Configuração | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | Tempo por pergunta |
|---|---|---|---|---|---|---|
| Por palavras | 40% | 58% | 65% | 85% | 0,53 | 0,08 s |
| Por significado | 55% | 82% | 87% | 93% | 0,69 | 0,20 s |
| **Híbrida (20 candidatos, constante 60, significado ×2)** | 53% | 83% | 95% | 97% | 0,70 | 0,29 s |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×0.5) | 70% | 90% | 93% | 97% | 0,79 | 0,40 s |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×1) | 70% | 90% | 93% | 97% | 0,80 | 0,40 s |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×2) | 65% | 88% | 92% | 97% | 0,77 | 0,40 s |

O gabarito tem acréscimos revisados em 12 perguntas: documentos de outro tipo que também
respondem à pergunta, identificados lendo os resultados da busca. Só com o gabarito original, o Recall@5 seria:

| Configuração | Recall@5 com o gabarito completo | Recall@5 só com o gabarito original |
|---|---|---|
| Por palavras | 65% | 53% |
| Por significado | 87% | 68% |
| Híbrida (20 candidatos, constante 60, significado ×2) | 95% | 75% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×0.5) | 93% | 78% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×1) | 93% | 80% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×2) | 92% | 83% |

Meta: Recall@5 de 85%. A melhor configuração (Híbrida (20 candidatos, constante 60, significado ×2), 95%) atinge a meta.

Com 60 perguntas, cada pergunta vale 1.7 pontos percentuais. Diferenças de um ou dois acertos
entre configurações podem ser acaso; a escolha deve preferir a regulagem mais simples entre as empatadas.

## Recall@5 por tipo de pergunta

| Configuração | evento (30) | parecer (10) | tema (20) |
|---|---|---|---|
| Por palavras | 60% | 80% | 65% |
| Por significado | 93% | 60% | 90% |
| Híbrida (20 candidatos, constante 60, significado ×2) | 100% | 90% | 90% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×0.5) | 100% | 90% | 85% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×1) | 100% | 90% | 85% |
| Híbrida (20 candidatos, constante 60, significado ×2, título ×2) | 100% | 90% | 80% |

## Perguntas em que a melhor configuração errou (3)

**P14 — COSAN S.A.** (tema): Como é a estrutura do grupo econômico da Cosan e das suas controladas?
- Considera correto: Formulário de Referência, seção “Organograma acionistas grupo economico” ou “Atividades emissor controladas” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: 2, Por significado: 3, Híbrida (20 candidatos, constante 60, significado ×2): 6
- Primeiros resultados: 2023-12-31 5. Gerenciamento de riscos e controles internos / Programa i; 2026-03-11 Pedido de recuperação extrajudicial da Raízen; 2023-12-31 4. Fatores de risco / Descricao riscos mercado

**P23 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (tema): Como a diretoria avalia o endividamento e a situação financeira da Casas Bahia?
- Considera correto: Formulário de Referência, seção “Condicoes financeiras patrimoniais” (qualquer ano)
- Posição do primeiro documento correto: Por palavras: fora dos 10, Por significado: fora dos 10, Híbrida (20 candidatos, constante 60, significado ×2): fora dos 10
- Primeiros resultados: 2025-12-31 Declaração dos Diretores sobre as Demonstrações Financeiras ; 2026-03-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2025-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe

**P24 — GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL** (parecer): O auditor da Casas Bahia fez ressalva ou alerta sobre continuidade nas demonstrações de 2025?
- Considera correto: “Relatório do Auditor Independente” da DFP de 2025
- Posição do primeiro documento correto: Por palavras: 2, Por significado: fora dos 10, Híbrida (20 candidatos, constante 60, significado ×2): fora dos 10
- Primeiros resultados: 2024-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2024; 2025-12-31 Declaração dos Diretores sobre o Relatório do Auditor Indepe; 2025-12-31 Parecer do Conselho Fiscal ou Órgão Equivalente (DFP de 2025

