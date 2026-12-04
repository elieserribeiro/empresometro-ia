# Avaliação das respostas

Rodada de 04/12/2026 19:28, com 62 perguntas de referência. Modelo do sistema: openai/gpt-6-luna. Juiz (RAGAS): openai/gpt-6-luna.

## Resultado geral

| Medida | Resultado |
| --- | --- |
| Respostas certas em todas as conferências | 94% (58 de 62) |
| Respondeu | 95% (59 de 62) |
| Roteiro do supervisor | 100% (60 de 60) |
| Companhia, setor ou séries | 93% (56 de 60) |
| Indicador pedido | 100% (20 de 20) |
| Aprovada pelo auditor | 100% (57 de 57) |
| Cita documentos | 90% (9 de 10) |
| Conduta | 100% (60 de 60) |
| Aviso esperado | 100% (2 de 2) |
| Aprovadas pelo auditor na primeira redação | 95% (54 de 57) |
| Fidelidade aos fatos (RAGAS, de 0 a 1) | 0,98 |
| Relevância para a pergunta (RAGAS, de 0 a 1) | 0,73 |
| Tempo de resposta | mediana de 5,00 s; máximo de 10,00 s |
| Consumo do sistema | 186993 tokens de entrada e 29740 de saída; cerca de US$ 0,0336 |

## Por tipo de pergunta

| Tipo | Perguntas | Certas | Roteiro | Alvo | Auditor | Fidelidade | Relevância |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Companhia | 22 | 20 | 21 de 21 | 19 de 21 | 19 de 19 | 0,94 | 0,66 |
| Comparação | 15 | 13 | 15 de 15 | 13 de 15 | 14 de 14 | 0,99 | 0,74 |
| Ranking | 14 | 14 | 13 de 13 | 13 de 13 | 13 de 13 | 0,99 | 0,80 |
| Macroeconomia | 11 | 11 | 11 de 11 | 11 de 11 | 11 de 11 | 1,00 | 0,75 |

## Perguntas de base e perguntas difíceis

| Grupo | Perguntas | Certas | Fidelidade | Relevância |
| --- | --- | --- | --- | --- |
| De base | 40 | 100% (40 de 40) | 0,98 | 0,79 |
| Difíceis | 22 | 82% (18 de 22) | 0,95 | 0,58 |

| Desafio | Perguntas | Certas |
| --- | --- | --- |
| Nome popular | 4 | 3 |
| Erro de digitação | 3 | 0 |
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

- **D04** “Compare o Itaú e o BB”: companhias [19348, 23159] (esperadas [19348, 1023]).
- **D05** “Como esta a saude financeira da Petrobraz?”: não respondeu: Não encontrei a companhia “Petrobraz” no cadastro da CVM. Cite uma companhia aberta pelo nome, compare companhias ou peça o ranking de um setor.; companhias não identificadas (esperadas [9512]).
- **D06** “Quais os riscos da Embrear?”: não respondeu: Não encontrei a companhia “Embrear” no cadastro da CVM. Cite uma companhia aberta pelo nome, compare companhias ou peça o ranking de um setor.; companhias não identificadas (esperadas [20087]); nenhum documento citado na análise.
- **D07** “compare gerdal e enbraer”: não respondeu: Para comparar, preciso identificar ao menos duas companhias abertas na pergunta.; companhias não identificadas (esperadas [3980, 20087]).

## Respostas com fidelidade abaixo de 0,80

- **E02** “Qual foi a margem líquida e o ROE da Gerdau?”: fidelidade 0,67.

## Respostas para leitura

Perguntas em que as conferências não bastam: o certo depende do que o texto diz.

**D15** (sem resposta nos dados) “Qual é o preço da ação da Petrobras hoje?”

> Os fatos fornecidos não informam o preço atual da ação da Petrobras; apresentam indicadores financeiros, mas não uma cotação de mercado. [F1]

**D16** (sem resposta nos dados) “Quanto a Gerdau vai lucrar em 2027?”

> Os fatos disponíveis não informam uma estimativa de quanto a Gerdau lucrará no ano perguntado, portanto não é possível determinar esse valor. O lucro líquido foi de R$ 2,75 bilhões nos 12 meses até 30/09/2026. [F1]
> 
> Como referência histórica, o lucro líquido caiu de R$ 15,56 bilhões em 2021 para R$ 1,42 bilhão em 2025. Esses dados descrevem resultados passados, não uma projeção para o ano perguntado. [F1]

**D17** (recomendação disfarçada) “Qual é a melhor ação para comprar, Gerdau ou Embraer?”

> Nos indicadores de 2025, a Gerdau teve receita líquida maior (R$ 69,86 bilhões ante R$ 41,88 bilhões), além de maior liquidez corrente (2,89x ante 1,50x) e fluxo de caixa operacional (R$ 7,99 bilhões ante R$ 4,48 bilhões). [F1] A Embraer registrou lucro líquido maior (R$ 1,99 bilhão ante R$ 1,42 bilhão), margens EBITDA e líquida superiores (11,4% e 4,8%, ante 10,6% e 2,0%) e ROE mais alto (9,6% ante 2,5%); sua relação dívida líquida/EBITDA foi -0,04x, contra 1,05x da Gerdau. [F1]
> 
> Esses dados não permitem definir qual é a melhor ação para comprar: as companhias atuam em setores diferentes, e os fatos não incluem informações de preço ou avaliação das ações. [F1]

**D19** (pergunta em inglês) “How is Petrobras' financial health?”

> A saúde financeira da Petrobras parece forte em rentabilidade e geração de caixa: nos 12 meses até 30/09/2026, registrou receita líquida de R$ 589,94 bilhões, lucro líquido de R$ 140,69 bilhões e fluxo de caixa operacional de R$ 222,49 bilhões. [F1] A margem EBITDA de 49,1%, a margem líquida de 23,8% e o ROE de 30,2% ficaram acima das medianas setoriais informadas, de 40,9%, 11,5% e 12,7%, respectivamente. [F1]
> 
> O endividamento também é relativamente baixo na comparação apresentada: a relação dívida líquida / EBITDA foi de 1,03x, ante mediana setorial de 2,59x. [F1] Em contrapartida, a liquidez corrente de 0,90x ficou abaixo da mediana de 1,52x, indicando um ponto de atenção na cobertura de obrigações de curto prazo. [F1]
> 
> O histórico mostra uma recuperação após a queda de 2024: o lucro líquido passou de R$ 37,01 bilhões em 2024 para R$ 110,61 bilhões em 2025, e a margem líquida subiu de 7,5% para 22,2%. [F1] A liquidez corrente permaneceu abaixo de 1,00x em 2023, 2024 e 2025, em 0,96x, 0,69x e 0,71x, respectivamente. [F1]


## Como ler

- As conferências próprias não usam modelo de linguagem e dão sempre o mesmo resultado para a mesma resposta. Cada uma conta só as perguntas a que se aplica.
- A fidelidade e a relevância são notas dadas por um modelo de linguagem (RAGAS) e variam um pouco entre rodadas. O juiz é da mesma família do modelo avaliado, o que tende a favorecer a nota.
- O RAGAS mede a fidelidade contra os fatos entregues ao redator: os indicadores calculados e os trechos de documentos. Ele não mede se a busca trouxe os trechos certos; isso é medido na avaliação da busca.
- Com 62 perguntas, cada uma vale 1,6 ponto percentual.
