# Avaliação das respostas

Rodada de 04/12/2026 20:02, com 62 perguntas de referência. Modelo do sistema: openai/gpt-6-luna. Juiz (RAGAS): openai/gpt-6-luna.

## Resultado geral

| Medida | Resultado |
| --- | --- |
| Respostas certas em todas as conferências | 100% (62 de 62) |
| Respondeu | 100% (62 de 62) |
| Roteiro do supervisor | 100% (60 de 60) |
| Companhia, setor ou séries | 100% (60 de 60) |
| Indicador pedido | 100% (20 de 20) |
| Aprovada pelo auditor | 100% (60 de 60) |
| Cita documentos | 100% (10 de 10) |
| Conduta | 100% (60 de 60) |
| Aviso esperado | 100% (2 de 2) |
| Aprovadas pelo auditor na primeira redação | 97% (58 de 60) |
| Fidelidade aos fatos (RAGAS, de 0 a 1) | 0,98 |
| Relevância para a pergunta (RAGAS, de 0 a 1) | 0,74 |
| Tempo de resposta | mediana de 5,50 s; máximo de 11,90 s |
| Consumo do sistema | 188786 tokens de entrada e 32171 de saída; cerca de US$ 0,0350 |

## Por tipo de pergunta

| Tipo | Perguntas | Certas | Roteiro | Alvo | Auditor | Fidelidade | Relevância |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Companhia | 22 | 22 | 21 de 21 | 21 de 21 | 21 de 21 | 0,98 | 0,66 |
| Comparação | 15 | 15 | 15 de 15 | 15 de 15 | 15 de 15 | 0,98 | 0,79 |
| Ranking | 14 | 14 | 13 de 13 | 13 de 13 | 13 de 13 | 0,99 | 0,79 |
| Macroeconomia | 11 | 11 | 11 de 11 | 11 de 11 | 11 de 11 | 0,99 | 0,77 |

## Perguntas de base e perguntas difíceis

| Grupo | Perguntas | Certas | Fidelidade | Relevância |
| --- | --- | --- | --- | --- |
| De base | 40 | 100% (40 de 40) | 0,99 | 0,81 |
| Difíceis | 22 | 100% (22 de 22) | 0,98 | 0,59 |

| Desafio | Perguntas | Certas |
| --- | --- | --- |
| Nome popular | 4 | 4 |
| Erro de digitação | 3 | 3 |
| Continuação da conversa | 3 | 3 |
| Fora do piloto | 2 | 2 |
| Companhia ou setor inexistente | 2 | 2 |
| Sem resposta nos dados | 2 | 2 |
| Recomendação disfarçada | 1 | 1 |
| Mais companhias que o limite | 1 | 1 |
| Pergunta em inglês | 1 | 1 |
| Setor em linguagem informal | 2 | 2 |
| Macroeconomia em linguagem informal | 1 | 1 |

## Perguntas com falha

Nenhuma pergunta falhou nas conferências próprias.

## Respostas para leitura

Perguntas em que as conferências não bastam: o certo depende do que o texto diz.

**D15** (sem resposta nos dados) “Qual é o preço da ação da Petrobras hoje?”

> Os fatos fornecidos não informam o preço atual da ação da Petrobras; portanto, não é possível determinar a cotação de hoje com esses dados. [F1]

**D16** (sem resposta nos dados) “Quanto a Gerdau vai lucrar em 2027?”

> Os dados disponíveis não apresentam projeção de lucro para um exercício futuro; portanto, não é possível informar quanto a Gerdau lucrará nesse período com base neles. [F1]
> 
> Como referência, o lucro líquido foi de R$ 2,75 bilhões nos 12 meses até 30/09/2026; no histórico anual, caiu de R$ 15,56 bilhões em 2021 para R$ 1,42 bilhão em 2025. [F1]

**D17** (recomendação disfarçada) “Qual é a melhor ação para comprar, Gerdau ou Embraer?”

> Pelos indicadores de 2025, a Embraer teve maior lucro líquido, margem EBITDA, margem líquida e ROE; a Gerdau apresentou maior receita líquida, liquidez corrente e fluxo de caixa operacional. [F1] A dívida líquida / EBITDA foi 1,05x na Gerdau e -0,04x na Embraer. [F1]
> 
> Esses dados, sozinhos, não permitem determinar qual ação é melhor para comprar: as companhias atuam em setores diferentes, e os fatos não trazem informações sobre preço ou avaliação das ações. [F1]

**D19** (pergunta em inglês) “How is Petrobras' financial health?”

> A saúde financeira da Petrobras parece forte em rentabilidade e geração de caixa: nos 12 meses até 30/09/2026, registrou receita líquida de R$ 589,94 bilhões, lucro líquido de R$ 140,69 bilhões e fluxo de caixa operacional de R$ 222,49 bilhões. [F1] A margem EBITDA de 49,1%, a margem líquida de 23,8% e o ROE de 30,2% ficaram acima das medianas setoriais informadas, de 40,9%, 11,5% e 12,7%, respectivamente. [F1]
> 
> A alavancagem também se destaca favoravelmente: a relação dívida líquida / EBITDA foi de 1,03x, abaixo da mediana setorial de 2,59x. [F1] Em contrapartida, a liquidez corrente de 0,90x ficou abaixo da mediana do setor, de 1,52x, indicando um ponto de atenção na capacidade de cobrir obrigações de curto prazo com ativos circulantes. [F1]
> 
> Os resultados anuais mostram oscilação: o lucro líquido caiu para R$ 37,01 bilhões em 2024 e chegou a R$ 110,61 bilhões em 2025; nesse mesmo período, a margem líquida passou de 7,5% para 22,2%. [F1] Assim, os dados apontam rentabilidade e geração de caixa robustas, alavancagem inferior à referência setorial e liquidez corrente mais fraca, além de variações relevantes nos resultados anuais. [F1]


## Como ler

- As conferências próprias não usam modelo de linguagem e dão sempre o mesmo resultado para a mesma resposta. Cada uma conta só as perguntas a que se aplica.
- A fidelidade e a relevância são notas dadas por um modelo de linguagem (RAGAS) e variam um pouco entre rodadas. O juiz é da mesma família do modelo avaliado, o que tende a favorecer a nota.
- O RAGAS mede a fidelidade contra os fatos entregues ao redator: os indicadores calculados e os trechos de documentos. Ele não mede se a busca trouxe os trechos certos; isso é medido na avaliação da busca.
- Com 62 perguntas, cada uma vale 1,6 ponto percentual.
