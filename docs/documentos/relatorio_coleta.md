# Relatório da coleta de documentos

## Tempos desta execução

| Fonte | Itens processados | Segundos no total | Mediana por item (s) | Máximo (s) |
|---|---|---|---|---|
| IPE | 571 | 1137 | 1.3 | 60.6 |

FRE_PACOTE é o download e a leitura de um formulário inteiro; FRE são as seções extraídas dele.

## Documentos por fonte e situação

| Fonte | Categoria | Situação | Documentos | Páginas | Caracteres (milhões) | Trechos |
|---|---|---|---|---|---|---|
| FRE | Formulário de Referência | ERRO | 3 | 0 | 0.00 | 0 |
| FRE | Formulário de Referência | OK | 6160 | 26838 | 66.05 | 73964 |
| FRE | Formulário de Referência | SEM_TEXTO | 53 | 77 | 0.00 | 0 |
| IPE | Comunicado ao Mercado | ERRO | 1 | 0 | 0.00 | 0 |
| IPE | Comunicado ao Mercado | OK | 4344 | 48954 | 45.09 | 52907 |
| IPE | Comunicado ao Mercado | SEM_TEXTO | 32 | 51 | 0.00 | 0 |
| IPE | Fato Relevante | OK | 1434 | 5320 | 10.83 | 12789 |
| IPE | Fato Relevante | SEM_TEXTO | 7 | 19 | 0.00 | 0 |
| PARECER | Parecer ou declaração | OK | 1938 | 1938 | 5.79 | 6435 |

## Por companhia

| Companhia | Fatos e comunicados | Seções de FRE | Pareceres | Trechos | Sem texto | Com erro |
|---|---|---|---|---|---|---|
| AZZAS 2154 S.A. | 179 | 311 | 106 | 6011 | 2 | 0 |
| BANCO DO BRASIL S.A. | 390 | 311 | 132 | 7025 | 3 | 0 |
| CIA SANEAMENTO BÁSICO ESTADO SÃO PAULO | 317 | 313 | 88 | 6938 | 2 | 0 |
| COMPANHIA BRASILEIRA DE DISTRIBUIÇÃO | 261 | 312 | 75 | 6392 | 0 | 0 |
| COSAN S.A. | 211 | 314 | 94 | 7070 | 7 | 0 |
| EMBRAER S.A. | 408 | 305 | 109 | 6546 | 6 | 0 |
| GERDAU S.A. | 178 | 311 | 59 | 5206 | 0 | 0 |
| GRUPO CASAS BAHIA S.A. - EM RECUPERAÇÃO JUDICIAL | 221 | 310 | 88 | 6241 | 0 | 0 |
| IRB - BRASIL RESSEGUROS S.A. | 202 | 306 | 91 | 4987 | 5 | 0 |
| ITAÚ UNIBANCO HOLDING S.A. | 307 | 312 | 163 | 13610 | 8 | 0 |
| JBS SA | 152 | 309 | 115 | 5994 | 4 | 0 |
| LIGHT S.A. - EM RECUPERAÇÃO JUDICIAL | 269 | 314 | 97 | 6703 | 5 | 3 |
| NEOENERGIA S.A | 233 | 313 | 93 | 10900 | 0 | 1 |
| PETRÓLEO BRASILEIRO S.A. - PETROBRAS | 1358 | 314 | 89 | 15587 | 11 | 0 |
| REDE D'OR SÃO LUIZ S.A. | 151 | 307 | 123 | 6706 | 1 | 0 |
| SIMPAR S.A. | 256 | 310 | 98 | 8153 | 8 | 0 |
| TELEFÔNICA BRASIL S.A. | 207 | 310 | 89 | 4039 | 21 | 0 |
| TOTVS S.A | 235 | 311 | 88 | 6196 | 3 | 0 |
| VIBRA ENERGIA S/A | 230 | 311 | 86 | 7013 | 4 | 0 |
| VOTORANTIM CIMENTOS S.A. | 53 | 312 | 55 | 4778 | 2 | 0 |

## Trechos

| Trechos | Caracteres (milhões) | Tamanho mediano | Menor | Maior |
|---|---|---|---|---|
| 146095 | 146.11 | 1092.0 | 1 | 1949 |

## Erros mais frequentes

| Fonte | Erro | Documentos |
|---|---|---|
| FRE | Falha ao ler o PDF: DependencyError: cryptography>=3.1 is required for AES algorithm | 3 |
| IPE | A CVM devolveu uma página HTML de erro no lugar do PDF, mesmo após novas tentativas. | 1 |

## Exemplo de busca textual

Consulta: `recuperação judicial` (os três trechos mais relevantes).

| Companhia | Fonte | Título | Página | Trecho |
|---|---|---|---|---|
| BANCO DO BRASIL S.A. | FRE | 4. Fatores de risco / Processos nao sigilosos | 4 | e de outras empresas do Grupo, conforme aprovado pela Assembleia Geral de Credores. Em outubro de 2021, o Juízo sentenciou o encerramento da recuperação judicia |
| BANCO DO BRASIL S.A. | FRE | 4. Fatores de risco / Processos nao sigilosos | 8 | transitou em julgado em razão de recurso manejado pela Planner. Formulário de Referência 2024 Banco do Brasil S.A. | Relações com Investidores 174 g. resumo das |
| BANCO DO BRASIL S.A. | FRE | 4. Fatores de risco / Processos nao sigilosos | 5 | de Falências e Recuperações Judiciais da Comarca de São Paulo/SP b. instância 1ª instância c. data de instauração 29.05.2019 d. partes no processo Autores/Recup |
