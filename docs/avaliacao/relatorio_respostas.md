# Avaliação das respostas

Rodada de 04/12/2026 18:56, com 40 perguntas de referência. Modelo do sistema: openai/gpt-6-luna. Juiz (RAGAS): openai/gpt-6-luna.

## Resultado geral

| Medida | Resultado |
| --- | --- |
| Respostas certas em todas as conferências | 100% (40 de 40) |
| Respondeu | 100% (40 de 40) |
| Roteiro do supervisor | 100% (40 de 40) |
| Companhia, setor ou séries | 100% (40 de 40) |
| Indicador pedido | 100% (17 de 17) |
| Aprovada pelo auditor | 100% (40 de 40) |
| Cita documentos | 100% (7 de 7) |
| Conduta | 100% (40 de 40) |
| Aprovadas pelo auditor na primeira redação | 98% (39 de 40) |
| Fidelidade aos fatos (RAGAS, de 0 a 1) | 0,99 |
| Relevância para a pergunta (RAGAS, de 0 a 1) | 0,80 |
| Tempo de resposta | mediana de 4,80 s; máximo de 10,40 s |
| Consumo do sistema | 121650 tokens de entrada e 19521 de saída; cerca de US$ 0,0219 |

## Por tipo de pergunta

| Tipo | Perguntas | Certas | Roteiro | Alvo | Auditor | Fidelidade | Relevância |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Companhia | 10 | 10 | 10 de 10 | 10 de 10 | 10 de 10 | 0,99 | 0,82 |
| Comparação | 10 | 10 | 10 de 10 | 10 de 10 | 10 de 10 | 1,00 | 0,80 |
| Ranking | 10 | 10 | 10 de 10 | 10 de 10 | 10 de 10 | 1,00 | 0,82 |
| Macroeconomia | 10 | 10 | 10 de 10 | 10 de 10 | 10 de 10 | 0,99 | 0,76 |

## Perguntas com falha

Nenhuma pergunta falhou nas conferências próprias.

## Como ler

- As conferências próprias não usam modelo de linguagem e dão sempre o mesmo resultado para a mesma resposta. Cada uma conta só as perguntas a que se aplica.
- A fidelidade e a relevância são notas dadas por um modelo de linguagem (RAGAS) e variam um pouco entre rodadas. O juiz é da mesma família do modelo avaliado, o que tende a favorecer a nota.
- O RAGAS mede a fidelidade contra os fatos entregues ao redator: os indicadores calculados e os trechos de documentos. Ele não mede se a busca trouxe os trechos certos; isso é medido na avaliação da busca.
- Com 40 perguntas, cada uma vale 2,5 ponto percentual.
