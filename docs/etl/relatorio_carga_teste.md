# Relatório de carga do banco

## Execução

| Arquivo | Situação | Documentos | Linhas | Linhas órfãs | Segundos |
|---|---|---|---|---|---|
| cad_cia_aberta.csv | carregado | 678 | - | - | 0.1 |
| itr_cia_aberta_2026.zip | carregado | 2003 | 3384284 | 0 | 39.4 |

Linha órfã: linha de demonstração cuja companhia, data e versão não constam do índice do arquivo.

## Tabelas

Tamanho total do banco: **934 MB**

| Tabela | Linhas | Tamanho |
|---|---|---|
| setor | 53 | 88 kB |
| companhia | 690 | 560 kB |
| companhia_mercado | 549 | 136 kB |
| documento | 2766 | 1152 kB |
| demonstracao_linha | 4572425 | 904 MB |
| composicao_capital | 2583 | 328 kB |
| parecer | 10251 | 19 MB |
| carga_arquivo | 3 | 48 kB |

## Companhias

| Ativa | Companhias | Com algum documento |
|---|---|---|
| sim | 656 | 640 |
| não | 34 | 34 |

| Situação do emissor (ativas) | Companhias |
|---|---|
| FASE OPERACIONAL | 606 |
| EM RECUPERAÇÃO JUDICIAL OU EQUIVALENTE | 24 |
| FASE PRÉ-OPERACIONAL | 9 |
| EM RECUPERAÇÃO EXTRAJUDICIAL | 6 |
| LIQUIDAÇÃO EXTRAJUDICIAL | 6 |
| FALIDA | 2 |
| PARALISADA | 2 |
| EM LIQUIDAÇÃO JUDICIAL | 1 |

| Companhias ativas por quantidade de mercados | Companhias |
|---|---|
| 0 | 214 |
| 1 | 353 |
| 2 | 85 |
| 3 | 4 |

| Setor-base | Setores da CVM reunidos | Companhias ativas |
|---|---|---|
| Energia Elétrica | 2 | 105 |
| Serviços Transporte e Logística | 2 | 105 |
| Construção Civil, Mat. Constr. e Decoração | 2 | 57 |
| Comércio (Atacado e Varejo) | 2 | 51 |
| Saneamento, Serv. Água e Gás | 2 | 36 |
| Máquinas, Equipamentos, Veículos e Peças | 2 | 27 |
| Sem Setor Principal | 1 | 25 |
| Telecomunicações | 2 | 25 |
| Bancos | 2 | 22 |
| Alimentos | 2 | 21 |
| Metalurgia e Siderurgia | 2 | 20 |
| Serviços Médicos | 2 | 18 |
| Têxtil e Vestuário | 1 | 18 |
| Comunicação e Informática | 2 | 16 |
| Petróleo e Gás | 2 | 14 |
| Agricultura (Açúcar, Álcool e Cana) | 2 | 13 |
| Educação | 2 | 13 |
| Farmacêutico e Higiene | 1 | 10 |
| Extração Mineral | 2 | 8 |
| Securitização de Recebíveis | 1 | 8 |
| Petroquímicos e Borracha | 1 | 7 |
| Hospedagem e Turismo | 2 | 6 |
| Intermediação Financeira | 2 | 6 |
| Seguradoras e Corretoras | 2 | 6 |
| Brinquedos e Lazer | 2 | 5 |
| Papel e Celulose | 2 | 5 |
| Arrendamento Mercantil | 1 | 2 |
| Bebidas e Fumo | 1 | 2 |
| Crédito Imobiliário | 1 | 2 |
| Bolsas de Valores/Mercadorias e Futuros | 1 | 1 |
| Embalagens | 1 | 1 |
| Reflorestamento | 1 | 1 |

## Documentos

| Tipo | Ano | Documentos | Vigentes | Versões anteriores | Companhias |
|---|---|---|---|---|---|
| DFP | 2025 | 763 | 673 | 90 | 673 |
| ITR | 2026 | 2003 | 1911 | 92 | 652 |

### Os arquivos trazem os valores das versões anteriores?

| Versão | Documentos | Com linhas de demonstração | Sem linhas |
|---|---|---|---|
| vigente | 2584 | 2583 | 1 |
| anterior | 182 | 0 | 182 |

## Linhas das demonstrações

| Ano | Demonstração | Linhas | Em milhares | Em unidades | Sem valor |
|---|---|---|---|---|---|
| 2025 | BPA | 150515 | 146577 | 3938 | 0 |
| 2025 | BPP | 255402 | 248400 | 7002 | 0 |
| 2025 | DFC_MD | 1358 | 1232 | 126 | 0 |
| 2025 | DFC_MI | 115293 | 113567 | 1726 | 0 |
| 2025 | DMPL | 480184 | 468346 | 11838 | 0 |
| 2025 | DRA | 13526 | 13270 | 256 | 0 |
| 2025 | DRE | 75467 | 73459 | 2008 | 0 |
| 2025 | DVA | 96396 | 93782 | 2614 | 0 |
| 2026 | BPA | 425750 | 415360 | 10390 | 0 |
| 2026 | BPP | 723686 | 705384 | 18302 | 0 |
| 2026 | DFC_MD | 2836 | 2454 | 382 | 0 |
| 2026 | DFC_MI | 313026 | 309036 | 3990 | 0 |
| 2026 | DMPL | 1232418 | 1202894 | 29524 | 0 |
| 2026 | DRA | 61258 | 60216 | 1042 | 0 |
| 2026 | DRE | 355952 | 347294 | 8658 | 0 |
| 2026 | DVA | 269358 | 262674 | 6684 | 0 |

### Linhas repetidas na chave completa

Grupos de linhas com o mesmo documento, demonstração, escopo, exercício, período, coluna e código de conta.

| Demonstração | Grupos repetidos | Com descrições diferentes | Com valores diferentes | Idênticos |
|---|---|---|---|---|
| BPA | 1888 | 0 | 16 | 1872 |
| BPP | 3130 | 0 | 63 | 3067 |
| DFC_MD | 182 | 0 | 7 | 175 |
| DFC_MI | 602 | 2 | 0 | 600 |
| DMPL | 5943 | 0 | 78 | 5865 |
| DRA | 200 | 0 | 0 | 200 |
| DRE | 1134 | 0 | 23 | 1111 |
| DVA | 1250 | 0 | 54 | 1196 |

### Conferência: ativo total igual a passivo total

Documentos vigentes, consolidado, último exercício: conta 1 do balanço ativo comparada à conta 2 do passivo.

| Documentos comparados | Iguais | Diferentes |
|---|---|---|
| 1695 | 1695 | 0 |
