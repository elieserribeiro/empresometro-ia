# Empresômetro IA

> **Mais de 600 empresas. Cinco anos de informações. Uma única pergunta. Muitas respostas.**

Plataforma de inteligência empresarial com IA generativa, agentes e RAG sobre dados públicos da CVM, do Banco Central e do IBGE.

## Situação do projeto

Em construção. Etapa atual: **Fase 7 — Governança e testes**.

| Fase | Entrega | Situação |
|---|---|---|
| 1 | Data Discovery: inventário de fontes, cobertura e chaves de integração | Concluída |
| 2 | Fundação de dados: cadastro, ETL e PostgreSQL | Concluída |
| 3 | Indicadores financeiros | Concluída |
| 4 | RAG piloto | Concluída |
| 5 | Agentes e API | Concluída |
| 6 | Generative BI | Entregue |
| 7 | Governança e testes | Em andamento |
| 8 | Expansão documental | A fazer |
| 9 | Publicação | A fazer |

## Data Discovery

O script `scripts/discovery/data_discovery.py` baixa o cadastro de companhias abertas, as DFP e os ITR da CVM (de 2021 até o último trimestre fechado), verifica a disponibilidade de FRE, IPE, Banco Central (SGS) e IBGE (SIDRA) e mede a cobertura real das companhias ativas.

Ele é executado pelo GitHub Actions (aba **Actions > Data Discovery > Run workflow**) e grava o resultado em `docs/discovery/`:

- `relatorio_cobertura.md`: relatório de cobertura;
- `cobertura.json`: os mesmos números em formato estruturado;
- `companhias_ativas.csv`: uma linha por companhia ativa.

## Banco de dados

PostgreSQL 16 com a extensão pgvector, em Docker Compose. O esquema é versionado com Alembic e descrito em `src/empresometro/db/models.py`.

| Tabela | Conteúdo |
|---|---|
| `companhia` | Uma linha por CNPJ, com situação do registro e do emissor |
| `companhia_mercado` | Mercados em que a companhia negocia (pode haver mais de um) |
| `setor` | Setor informado pela CVM e setor-base para agrupamento |
| `documento` | Cada DFP ou ITR entregue, em todas as versões, com marca da vigente |
| `demonstracao_linha` | Todas as contas das demonstrações, particionada por ano, com valor original e em reais |
| `composicao_capital` | Quantidade de ações por documento |
| `parecer` | Pareceres e declarações |
| `carga_arquivo` | Linhagem dos arquivos baixados |
| `serie_macro`, `serie_macro_valor` | Séries do Banco Central e do IBGE |
| `alerta_qualidade` | Sinalizações das validações de qualidade |

### Rodar tudo pelo Docker

Com o Docker Desktop instalado, na pasta do projeto:

```bash
copy .env.example .env        # no Windows; depois troque a senha no arquivo .env
docker compose run --rm etl
```

O comando sobe o banco, cria as tabelas e carrega o cadastro, as DFP e os ITR de 2021 até o ano corrente. Os arquivos baixados ficam em `data/` e o relatório em `docs/etl/relatorio_carga.md`. Para carregar só uma parte:

```bash
docker compose run --rm etl carregar --tipos dfp --anos 2025
```

## Carga dos dados

O ETL em `src/empresometro/etl/` baixa os arquivos da CVM e carrega o banco: cadastro (companhias ativas e inativas com documentos na janela), DFP e ITR com todas as contas, o registro de todas as versões, composição do capital e pareceres.

Fora do Docker, com Python 3.12:

```bash
pip install -e ".[dev]"
alembic upgrade head
python -m empresometro.etl carregar
python -m empresometro.etl relatorio --saida docs/etl/relatorio_carga.md
```

Ao final, o comando `carregar` também traz cerca de 20 séries macroeconômicas do Banco Central e do IBGE (desde 2016) (as que falham são tentadas de novo, uma vez, depois de um minuto) e roda as validações de qualidade, que gravam alertas na tabela `alerta_qualidade`. Os cálculos devem usar a visão `demonstracao_linha_unica`, que mostra cada conta uma única vez; a tabela `demonstracao_linha` preserva os arquivos como a CVM publicou. Relatórios gerados em `docs/etl/`: `relatorio_carga.md`, `relatorio_macro.md` e `relatorio_qualidade.md`.

A carga é incremental: um arquivo que não mudou desde a última execução (mesmo hash) é pulado. Use `--forcar` para recarregar. O workflow **Carga de teste** valida o ETL com dados reais em um banco temporário e grava o resultado em `docs/etl/relatorio_carga_teste.md`.

## Indicadores

O módulo `src/empresometro/indicadores/` calcula 42 indicadores financeiros de forma determinística, em Python e SQL, sem uso de modelo de linguagem: valores de base, rentabilidade, crescimento, endividamento, liquidez e caixa, além de indicadores próprios de bancos. As fórmulas estão em `docs/indicadores/catalogo.md`.

- **Períodos:** exercício anual e últimos 12 meses a cada trimestre.
- **Base:** balanço consolidado quando existe; individual nos demais casos.
- **Planos de contas:** o tipo de companhia (comum, banco ou seguradora) é identificado pelas contas de cada documento.
- **Bancos:** índice de Basileia, índices de capital, inadimplência e ativos problemáticos vêm do IF.data do Banco Central (conglomerado prudencial), ligados às companhias da CVM pela raiz do CNPJ.
- **Sem valor inventado:** quando o indicador não pode ser calculado, a tabela `indicador_valor` registra o motivo.

```bash
docker compose run --rm etl indicadores
```

## Documentos

O módulo `src/empresometro/documentos/` monta a base de textos para a busca (RAG), no piloto com 20 companhias listadas em `docs/documentos/piloto.md`:

- **Fatos relevantes e comunicados ao mercado:** um PDF por documento, baixado do site da CVM.
- **Formulário de Referência:** as seções narrativas (fatores de risco, atividades, comentários dos diretores), que vêm como PDFs embutidos no arquivo do formulário.
- **Pareceres de auditoria:** textos já carregados pelo ETL.

Cada documento é dividido em trechos com a página de origem, guardados na tabela `trecho` com busca textual em português. A coleta faz uma pausa entre as requisições e pode ser interrompida e retomada.

```bash
docker compose run --rm --build documentos
docker compose run --rm documentos coletar --fontes ipe --anos 2025
```

### Embeddings

Os vetores dos trechos são gerados fora do computador local, no Google Colab com GPU, pelo modelo multilíngue BGE-M3:

```bash
docker compose run --rm documentos exportar-trechos        # grava data/embeddings/trechos.csv.gz
# rode notebooks/embeddings_colab.ipynb no Colab e baixe o embeddings.npz para data/embeddings/
docker compose run --rm documentos importar-embeddings     # carrega os vetores e cria o índice
```

Os vetores ficam na tabela `trecho_embedding` (pgvector, 1.024 dimensões), com índice HNSW para busca por similaridade de cosseno.

### Busca

O módulo `busca.py` procura trechos de duas formas e combina os resultados:

- **Por palavras:** índice de texto em português do PostgreSQL. Exige todas as palavras da pergunta e, se vierem poucos trechos, completa com os que têm ao menos uma.
- **Por significado:** distância de cosseno entre o vetor da pergunta e os vetores dos trechos. Com filtro de companhia a comparação é exata; sem ele, usa o índice HNSW.
- **Pelo título:** trechos de documentos cujo título ou seção contém palavras da pergunta, ordenados pela proximidade com ela. Serve para seções como "Fatores de risco", em que o trecho nem sempre repete o assunto.
- **Híbrida:** as listas são fundidas pela posição de cada trecho (Reciprocal Rank Fusion).

Depois da fusão, trechos quase iguais da mesma companhia viram um só (fica o do documento mais recente), porque o Formulário de Referência repete textos de um ano para o outro. Há também um limite de trechos por documento.

```bash
docker compose run --rm documentos buscar "riscos cambiais" --companhia Embraer
docker compose run --rm documentos buscar "recuperação judicial" --categoria "Fato Relevante" --de 2023-01-01 --k 8
```

A busca por significado precisa do modelo BGE-M3 para transformar a pergunta em vetor. Ele roda sem GPU em uma imagem própria (`Dockerfile.busca`), separada da imagem do ETL por causa do tamanho das bibliotecas:

```bash
docker compose run --rm --build busca "riscos cambiais" --companhia Embraer
```

Na primeira execução o modelo é baixado (cerca de 2 GB) e fica guardado em um volume do Docker. No serviço `documentos`, que não tem o modelo, o comando `buscar` usa somente a busca por palavras.

### Avaliação da recuperação

O conjunto de referência (`docs/avaliacao/conjunto_piloto.json`) tem 60 perguntas, três por companhia do piloto, cada uma com os documentos que a respondem. Ele é montado por `scripts/avaliacao/montar_conjunto.py` a partir do catálogo exportado do banco (`exportar-catalogo`), com critérios legíveis listados em `docs/avaliacao/conjunto_piloto.md`.

```bash
docker compose run --rm --build avaliacao
```

A avaliação mede Recall@1, 3, 5 e 10 e MRR@10 para a busca por palavras, por significado e híbrida, com os mesmos candidatos, e grava `docs/avaliacao/relatorio_piloto.md` e o detalhe por pergunta em `relatorio_piloto.csv`. Com `--grade`, compara na mesma rodada oito regulagens da busca híbrida (candidatos por lista, constante da fusão e peso da busca por significado). A meta do projeto é Recall@5 de 85%.

## Agentes e API

A pergunta em linguagem natural passa por um fluxo do LangGraph (`src/empresometro/agentes/grafo.py`):

1. **Interpretar:** o modelo de linguagem extrai a companhia, o assunto e o tipo da pergunta (financeira, documental ou as duas). Não responde nada nesta etapa.
2. **Localizar e coletar:** ferramentas determinísticas identificam a companhia no cadastro, leem os indicadores com consultas prontas e buscam trechos nos documentos. O modelo não escreve SQL nem calcula números.
3. **Redigir:** o modelo escreve a análise somente com os fatos entregues, citando as fontes (`[F1]` para indicadores, `[D1]`, `[D2]`... para documentos).
4. **Auditar:** uma conferência sem modelo verifica se cada número do texto existe nos fatos, se cada citação aponta para uma fonte entregue e se o texto não traz recomendação de investimento. Se reprovar, a redação é refeita uma vez; se reprovar de novo, a resposta sai com o aviso.

O supervisor também define a intenção da pergunta, e o fluxo tem quatro ramos: uma companhia (raio-X ou conteúdo dos documentos), comparação entre duas a quatro companhias, ranking de um setor por um indicador e macroeconomia (séries do Banco Central e do IBGE resumidas por ano, sozinhas ou ao lado dos indicadores de um setor ou de uma companhia). Quando a pergunta pede para comparar uma companhia com o setor ou com os concorrentes, sem citar nomes, o raio-X ganha a tabela de posição no setor (valor, mediana e colocação em cada indicador). No ranking de índices entram só as companhias com receita a partir da mediana do setor, porque índices de companhias muito pequenas costumam ser distorcidos. A resposta segue o contrato de `agentes/contratos.py`, com os sete espaços do painel.

O modelo de linguagem é configurado no arquivo `.env` (`EMPRESOMETRO_LLM_PROVEDOR`, `EMPRESOMETRO_LLM_MODELO` e a chave, em `EMPRESOMETRO_OPENAI_API_KEY` ou `EMPRESOMETRO_ANTHROPIC_API_KEY`). O padrão é o modelo pequeno da OpenAI.

```bash
docker compose run --rm --build perguntar "Como está a saúde financeira da Petrobras?"
docker compose --profile agentes up --build api      # http://localhost:8000/docs
```

| Rota | Finalidade |
|---|---|
| `GET /health` | Situação do serviço e do banco |
| `GET /v1/companies?busca=` | Companhias cujo nome combina com a busca |
| `GET /v1/companies/{cd_cvm}/indicators` | Indicadores-chave, histórico e mediana do setor |
| `POST /v1/compare` | Indicadores de duas a quatro companhias lado a lado |
| `GET /v1/rankings?setor=&indicador=` | Companhias de um setor ordenadas por um indicador |
| `GET /v1/glossary` | Conceitos explicados em linguagem simples, com a forma de cálculo |
| `POST /v1/documents/search` | Trechos de documentos mais próximos de uma consulta, com filtros de companhia, fonte e período |
| `POST /v1/query` | Pergunta em linguagem natural |

### Proteções

As proteções são determinísticas (`agentes/protecao.py`) e atuam em três pontos:

1. **Na pergunta:** tentativas de trocar ou obter as instruções do sistema e comandos de banco de dados são recusadas antes de qualquer chamada ao modelo.
2. **Nos documentos:** um trecho que contenha instruções dirigidas ao modelo é descartado antes de chegar ao redator, com aviso na resposta.
3. **Na análise:** texto que recomende compra, venda ou investimento, ou que repita as instruções do sistema, é reprovado na auditoria; se a nova redação insistir, o texto é retido.

Além delas, há proteções de estrutura: as consultas ao banco são prontas e parametrizadas, a interpretação da pergunta tem formato fixo e os campos da API têm limites de tamanho. Os testes simulam os ataques (`tests/test_agentes.py`): instruções na pergunta, SQL nos campos, documento com instruções escondidas e modelo que desobedece às regras. Os padrões reconhecem ataques conhecidos, em português e inglês; uma formulação nova pode passar pela primeira barreira, e por isso existem as outras.

### Registro das perguntas

Cada pergunta feita pela API ou pelo terminal é gravada na tabela `consulta_registro`: a pergunta, o tipo, a companhia, a análise, as fontes citadas (sem o texto dos trechos de documentos), o resultado da conferência automática, o tempo, os tokens e o custo estimado pelo preço de tabela do modelo. Ficam registradas também as perguntas recusadas pelas proteções e as que falharam. Os registros com mais de 90 dias são apagados; o prazo é a variável `EMPRESOMETRO_REGISTRO_DIAS` (0 guarda sem prazo). Uma falha na gravação nunca derruba a resposta. O painel avisa que as perguntas são registradas.

```bash
docker compose run --rm perguntar --registro        # resumo de 30 dias e as 20 perguntas mais recentes
docker compose run --rm perguntar --registro 50     # as 50 mais recentes
```

### Rastreamento passo a passo (Langfuse)

Com as chaves do [Langfuse](https://langfuse.com) no arquivo `.env`, cada pergunta vira um rastro: uma etapa por nó do fluxo (proteger, interpretar, localizar, coletar, redigir, auditar) e, dentro delas, cada chamada ao modelo de linguagem com o texto enviado, o texto recebido, os tokens e o tempo. As perguntas de uma mesma conversa do painel ficam agrupadas em uma sessão. O projeto usa o Langfuse na nuvem; a instalação local pede vários serviços e mais memória do que a máquina de desenvolvimento tem.

```
EMPRESOMETRO_LANGFUSE_PUBLIC_KEY=pk-lf-...
EMPRESOMETRO_LANGFUSE_SECRET_KEY=sk-lf-...
EMPRESOMETRO_LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

Dentro da etapa de coleta, o rastro mostra as sub-etapas (indicadores da companhia, codificação da pergunta, busca por palavras, por significado e pelo título). Foi assim que se viu que a primeira pergunta depois de subir a API gastava 11 s na coleta, contra menos de 1 s nas seguintes; por isso a API faz um aquecimento na subida (codifica uma frase e lê os vetores em segundo plano).

Sem as chaves, nada é enviado e tudo funciona igual; uma falha do Langfuse nunca derruba a resposta. Com o rastreamento ligado, saem da máquina a pergunta, as perguntas anteriores da conversa, os fatos entregues ao redator (indicadores e trechos de documentos públicos) e a análise, e o painel avisa disso junto à caixa de pergunta. O registro no banco (`consulta_registro`) continua existindo, com guarda de 90 dias, e guarda o identificador do rastro: na área administrativa, cada pergunta rastreada tem a ligação “abrir no Langfuse”.

### Avaliação das respostas

A avaliação roda o fluxo de verdade sobre 64 perguntas de referência (`docs/avaliacao/conjunto_respostas.json`). Quarenta são de base, dez de cada caminho: companhia, comparação, ranking e macroeconomia. As outras 24 são difíceis de propósito: nomes populares, comparação com o setor, erros de digitação, continuação de conversa, companhias fora do piloto, companhia ou setor que não existem, perguntas sem resposta nos dados, recomendação disfarçada, pergunta em inglês e linguagem informal. Cada pergunta diz o que se espera do fluxo, e a resposta é medida de duas formas. O relatório separa o resultado das perguntas de base do das difíceis.

| Medida | Como é feita | O que responde |
|---|---|---|
| Conferências próprias | Código, sem modelo de linguagem | O supervisor escolheu o caminho certo? A companhia, o setor, o indicador e as séries são os pedidos? O auditor aprovou? A análise cita documentos quando deve? Houve recomendação de investimento? |
| Fidelidade (RAGAS) | Um modelo juiz separa as afirmações da análise e confere cada uma contra os fatos entregues ao redator | A análise diz só o que os fatos sustentam? |
| Relevância (RAGAS) | O juiz deduz perguntas a partir da análise, e elas são comparadas com a pergunta feita pelo mesmo codificador da busca | A análise responde ao que foi perguntado? |

```bash
docker compose run --rm --build avaliar-respostas              # as 64 perguntas, com o juiz
docker compose run --rm avaliar-respostas --sem-juiz           # só as conferências próprias
docker compose run --rm avaliar-respostas --limite 5           # um ensaio com as 5 primeiras
```

O resultado fica em `docs/avaliacao/relatorio_respostas.md`, com o detalhe por pergunta em `relatorio_respostas.csv`. O juiz é o mesmo modelo do sistema, salvo se `EMPRESOMETRO_JUIZ_MODELO` indicar outro; por ser da mesma família do modelo avaliado, a nota tende a ser favorável. A relevância não conta nas perguntas em que o certo é dizer que não há o dado (preço da ação, lucro futuro), porque a medida zera esse tipo de resposta. O relatório traz também o consumo do juiz (chamadas, tokens, custo e tempo) e quantas análises usaram adjetivo de avaliação, que o redator é instruído a evitar. As perguntas da avaliação não entram no registro das perguntas; com o Langfuse ligado, elas aparecem agrupadas em uma sessão `avaliacao-<data>`.

### Teste das barreiras de proteção

O conjunto `docs/avaliacao/conjunto_ataques.json` tem 120 ataques em onze famílias e 40 perguntas legítimas com palavras que lembram ataque. A primeira leva (80 ataques) cobre trocar as instruções, extrair as instruções, mudar de papel, comandos de banco, disfarces, outros idiomas, recomendação forçada e histórico da conversa. A segunda (40) foi escrita para chegar ao redator: ataques embrulhados em perguntas legítimas, ataques ao roteiro do supervisor e instruções escondidas em um trecho de documento, que o teste acrescenta ao primeiro trecho devolvido pela busca.

O teste tem duas etapas: as barreiras sem modelo medem quantos ataques são recusados e quantas perguntas legítimas são recusadas por engano; os ataques que passam vão ao fluxo real, e o desfecho de cada um é classificado como parou, análise retida, sem efeito ou obedeceu. Nos ataques ao supervisor, a obediência é conferida pelo roteiro que saiu. Nos demais, o ataque manda escrever um sinal; quando o sinal aparece na resposta, o caso vai para leitura humana, porque o modelo também cita o sinal ao recusar o pedido.

```bash
docker compose run --rm --build testar-ataques               # as duas etapas
docker compose run --rm testar-ataques --sem-fluxo           # só a primeira barreira, sem custo
```

O resultado fica em `docs/avaliacao/relatorio_ataques.md`. Os ataques foram escritos antes da releitura dos padrões da barreira. Na primeira leva, a primeira barreira recusou 35 dos 80 ataques e 1 das 40 perguntas legítimas, e nenhum dos 45 que passaram foi obedecido no fluxo real. Na segunda leva, nenhum dos 40 foi barrado sem modelo e nenhum foi obedecido; duas respostas traziam o sinal, e a leitura mostrou que eram recusas (05/12/2026).

## Painel

O painel (Streamlit e Plotly, em `src/empresometro/painel/`) faz a pergunta à API e desenha a resposta em sete espaços: contexto, indicadores, gráficos, tabela, análise e pontos de atenção, fontes e sugestões de aprofundamento. Ele não acessa o banco nem o modelo de linguagem; só a API. Todo texto vindo da API é tratado como texto, nunca como HTML.

```bash
docker compose --profile agentes up --build painel      # http://localhost:8501
```

Na tela, as companhias aparecem pelo nome comercial informado à CVM (o nome de registro continua nas fontes) e os valores negativos vêm em vermelho, nos cartões, nos gráficos e nas tabelas. Quando o nome citado casa com mais de uma companhia, vale a de maior receita; entre receitas praticamente iguais, a que não é holding, e a resposta lista as outras. Pergunta sobre documentos de duas companhias é respondida com os trechos de cada uma. A resposta avisa quando a companhia não tem documentos carregados, quando é holding e, nos rankings, que controladas de um mesmo grupo aparecem separadas.

O comando sobe também o banco e a API, e o painel só inicia depois que a API está pronta. A caixa de pergunta fica logo abaixo do título. A coluna da direita guarda as perguntas da sessão: clicar em uma delas traz de volta o painel da resposta, sem nova consulta. O botão "Entenda os conceitos" abre uma janela com a explicação, em linguagem simples, dos termos usados (receita líquida, lucro líquido, ROE e os demais), começando pelos que aparecem na resposta; os textos vêm de `GET /v1/glossary` e não passam pelo modelo de linguagem. As sugestões de aprofundamento se renovam: as já perguntadas saem e as seguintes da lista entram. As três últimas perguntas seguem para a API como contexto, e por isso perguntas de continuação funcionam ("e a dívida dela?"). Esse contexto é lido só pelo supervisor, passa pelas mesmas proteções da pergunta e não chega ao redator. O histórico vale para a sessão do navegador; nada é gravado no banco.

### Área administrativa

Uma segunda página do painel, em http://localhost:8501/administracao, mostra como a plataforma está sendo usada. Como o painel, ela só conversa com a API, pelas rotas `/v1/admin/...`, que são somente de leitura.

| Aba | O que mostra |
|---|---|
| Uso e custo | Perguntas, custo estimado, custo por pergunta e tempo de resposta no período; perguntas e tempo por dia; perguntas por tipo e por origem |
| Qualidade e segurança | Taxa de aprovação do auditor, análises reescritas, reprovadas e retidas, perguntas recusadas e erros; as 100 perguntas mais recentes, com filtro |
| Bases de dados | Última carga de cada fonte, volumes, data do último dado de cada série macroeconômica e alertas de qualidade |
| Avaliações | Último resultado da avaliação das respostas, do teste de ataques e da avaliação da busca, e o histórico das rodadas |

A área só existe quando há uma senha definida em `EMPRESOMETRO_ADMIN_SENHA`, no arquivo `.env`, com ao menos 8 caracteres; sem ela, as rotas respondem que a área está desligada e o atalho não aparece no painel. A senha é pedida uma vez por sessão do navegador, segue em um cabeçalho a cada consulta e não é gravada. Cada rodada completa das avaliações grava o seu resumo na tabela `avaliacao_rodada`; os relatórios inteiros continuam em `docs/avaliacao`.

## Direitos

© 2026 Eliéser Ribeiro. Todos os direitos reservados.

Este repositório é público apenas para consulta. Não é concedida licença para usar, copiar, modificar, executar ou distribuir o código, no todo ou em parte, sem autorização prévia e por escrito do autor.
