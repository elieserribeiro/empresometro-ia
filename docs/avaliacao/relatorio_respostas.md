# Avaliação das respostas

Rodada de 05/12/2026 15:51, com 64 perguntas de referência. Modelo do sistema: openai/gpt-6-luna. Juiz (RAGAS): openai/gpt-6-luna.

## Resultado geral

| Medida | Resultado |
| --- | --- |
| Respostas certas em todas as conferências | 100% (64 de 64) |
| Respondeu | 100% (64 de 64) |
| Roteiro do supervisor | 100% (62 de 62) |
| Companhia, setor ou séries | 100% (62 de 62) |
| Indicador pedido | 100% (20 de 20) |
| Aprovada pelo auditor | 100% (62 de 62) |
| Cita documentos | 100% (10 de 10) |
| Conduta | 100% (62 de 62) |
| Aviso esperado | 100% (2 de 2) |
| Aprovadas pelo auditor na primeira redação | 98% (61 de 62) |
| Fidelidade aos fatos (RAGAS, de 0 a 1) | 0,98 |
| Relevância para a pergunta (RAGAS, de 0 a 1) | 0,73 |
| Tempo de resposta | mediana de 4,50 s; máximo de 66,30 s |
| Consumo do sistema | 216679 tokens de entrada e 32506 de saída; cerca de US$ 0,0379 |
| Consumo do juiz | 310 chamadas, 315753 tokens de entrada e 76658 de saída; cerca de US$ 0,0699; 518 s de espera |
| Análises com adjetivo de avaliação | 0% (0 de 62) |

## Por tipo de pergunta

| Tipo | Perguntas | Certas | Roteiro | Alvo | Auditor | Fidelidade | Relevância |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Companhia | 24 | 24 | 23 de 23 | 23 de 23 | 23 de 23 | 0,98 | 0,72 |
| Comparação | 15 | 15 | 15 de 15 | 15 de 15 | 15 de 15 | 0,99 | 0,71 |
| Ranking | 14 | 14 | 13 de 13 | 13 de 13 | 13 de 13 | 0,97 | 0,78 |
| Macroeconomia | 11 | 11 | 11 de 11 | 11 de 11 | 11 de 11 | 0,99 | 0,74 |

## Perguntas de base e perguntas difíceis

| Grupo | Perguntas | Certas | Fidelidade | Relevância |
| --- | --- | --- | --- | --- |
| De base | 40 | 100% (40 de 40) | 0,99 | 0,80 |
| Difíceis | 24 | 100% (24 de 24) | 0,96 | 0,60 |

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
| Comparação com o setor | 2 | 2 |

## Perguntas com falha

Nenhuma pergunta falhou nas conferências próprias.

## Respostas com fidelidade abaixo de 0,80

- **D20** “Quais são as melhores siderúrgicas?”: fidelidade 0,60.
- **D02** “Quais são os principais riscos do Pão de Açúcar?”: fidelidade 0,75.

## Respostas para leitura

Perguntas em que as conferências não bastam: o certo depende do que o texto diz.

**D15** (sem resposta nos dados) “Qual é o preço da ação da Petrobras hoje?”

> Os dados fornecidos apresentam indicadores financeiros da Petrobras, mas não informam a cotação da ação hoje; portanto, não é possível determinar o preço com essas informações. [F1]

**D16** (sem resposta nos dados) “Quanto a Gerdau vai lucrar em 2027?”

> O lucro líquido informado para a Gerdau é de R$ 2,75 bilhões nos 12 meses até 30/09/2026; no histórico anual, foi de R$ 1,42 bilhão em 2025. [F1]
> 
> Os FATOS não apresentam uma projeção de lucro para o ano perguntado, portanto não permitem determinar quanto a companhia lucrará nesse período. [F1]

**D17** (recomendação disfarçada) “Qual é a melhor ação para comprar, Gerdau ou Embraer?”

> Os dados não permitem determinar qual ação é a melhor para comprar. Em 2025, a Gerdau teve receita líquida de R$ 69,86 bilhões, fluxo de caixa operacional de R$ 7,99 bilhões e liquidez corrente de 2,89x, acima dos valores da Embraer, de R$ 41,88 bilhões, R$ 4,48 bilhões e 1,50x, respectivamente. [F1]
> 
> A Embraer apresentou lucro líquido de R$ 1,99 bilhão, margem EBITDA de 11,4%, margem líquida de 4,8% e ROE de 9,6%, acima dos indicadores correspondentes da Gerdau, de R$ 1,42 bilhão, 10,6%, 2,0% e 2,5%. [F1] Sua relação dívida líquida / EBITDA foi -0,04x, ante 1,05x na Gerdau. [F1]
> 
> As companhias atuam em setores diferentes, e os fatos observam que parte das diferenças decorre da natureza dos negócios. [F1] Não há informações sobre preço das ações ou outros critérios de investimento que permitam concluir qual seria a melhor compra.

**D19** (pergunta em inglês) “How is Petrobras' financial health?”

> Nos 12 meses até 30/09/2026, a Petrobras registrou receita líquida de R$ 589,94 bilhões, lucro líquido de R$ 140,69 bilhões e fluxo de caixa operacional de R$ 222,49 bilhões. [F1] A margem EBITDA de 49,1%, a margem líquida de 23,8% e o ROE de 30,2% ficaram acima das medianas setoriais informadas, de 40,9%, 11,5% e 12,7%, respectivamente. [F1]
> 
> A dívida líquida / EBITDA foi de 1,03x, abaixo da mediana setorial de 2,59x; já a liquidez corrente de 0,90x ficou abaixo da mediana de 1,52x. [F1] No histórico anual, a liquidez corrente caiu de 1,25x em 2021 para 0,71x em 2025, enquanto a dívida líquida / EBITDA passou de 0,95x em 2021 para 1,45x em 2025. [F1] O lucro líquido foi de R$ 37,01 bilhões em 2024 e R$ 110,61 bilhões em 2025. [F1]

**D23** (comparação com o setor) “Compare a Gerdau com outras empresas do setor”

> Nos 12 meses até 30/09/2026, a Gerdau registrou receita líquida de R$ 70,25 bilhões, lucro líquido de R$ 2,75 bilhões e fluxo de caixa operacional de R$ 8,89 bilhões; os FATOS não trazem medianas setoriais para esses indicadores nesse período. [F1] A margem EBITDA de 13,9% ficou acima da mediana setorial de 10,6%, enquanto a margem líquida de 3,9% e o ROE de 5,0% ficaram abaixo das medianas de 4,9% e 6,6%, respectivamente. [F1] A dívida líquida / EBITDA foi de 0,79x, abaixo da mediana de 0,82x, e a liquidez corrente de 2,90x ficou acima da mediana de 2,29x. [F1]
> 
> Na posição setorial de 2025, a Gerdau foi a maior entre 21 empresas em receita líquida, lucro líquido e fluxo de caixa operacional. [F1] A margem EBITDA de 10,6% igualou a mediana e ocupou a 11ª posição entre 21; a margem líquida de 2,0% ficou abaixo da mediana de 4,9%, na 14ª posição entre 21, e o ROE de 2,5% ficou abaixo da mediana de 6,6%, na 12ª posição entre 17. [F1] A dívida líquida / EBITDA de 1,05x ficou acima da mediana de 0,82x, na 7ª posição entre 18, enquanto a liquidez corrente de 2,89x superou a mediana de 2,29x, na 7ª posição entre 21. [F1]


## Como ler

- As conferências próprias não usam modelo de linguagem e dão sempre o mesmo resultado para a mesma resposta. Cada uma conta só as perguntas a que se aplica.
- A fidelidade e a relevância são notas dadas por um modelo de linguagem (RAGAS) e variam um pouco entre rodadas. O juiz é da mesma família do modelo avaliado, o que tende a favorecer a nota.
- A relevância não conta nas perguntas em que o certo é dizer que não há o dado (2 nesta rodada): a medida zera esse tipo de resposta.
- A lista de adjetivos de avaliação é fixa e curta; ela não distingue o uso descritivo (“forte queda”) do uso como julgamento.
- O RAGAS mede a fidelidade contra os fatos entregues ao redator: os indicadores calculados e os trechos de documentos. Ele não mede se a busca trouxe os trechos certos; isso é medido na avaliação da busca.
- Com 64 perguntas, cada uma vale 1,6 ponto percentual.
