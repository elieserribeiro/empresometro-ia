"""Linha de comando da camada documental.

Exemplos:
    python -m empresometro.documentos coletar
    python -m empresometro.documentos coletar --fontes ipe --anos 2025 --limite 20
    python -m empresometro.documentos exportar-trechos
    python -m empresometro.documentos importar-embeddings --arquivo data/embeddings/embeddings.npz
    python -m empresometro.documentos relatorio
    python -m empresometro.documentos buscar "riscos cambiais" --companhia Embraer
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

from ..etl.fontes import conectar
from .coleta import Progresso, coletar_fre, coletar_ipe, coletar_pareceres, ler_piloto
from .embeddings import MODELO_PADRAO, criar_indice, exportar_trechos, importar_embeddings, situacao
from .relatorio import gerar_relatorio_coleta


def _exportar_catalogo(conn, saida: Path) -> int:
    """Lista os documentos coletados (sem o texto completo), para montar o conjunto de avaliação."""
    import csv

    linhas = conn.execute(
        """
        SELECT d.chave_origem, c.cd_cvm, c.denominacao, d.fonte, d.categoria, d.tipo, d.secao, d.titulo,
               d.dt_referencia, d.paginas, d.caracteres,
               (SELECT count(*) FROM trecho t WHERE t.documento_texto_id = d.id) AS trechos,
               (SELECT left(regexp_replace(t.texto, '\\s+', ' ', 'g'), 220) FROM trecho t
                 WHERE t.documento_texto_id = d.id ORDER BY t.ordem LIMIT 1) AS inicio
        FROM documento_texto d
        JOIN companhia c ON c.id = d.companhia_id
        WHERE d.situacao = 'OK' AND EXISTS (SELECT 1 FROM trecho t WHERE t.documento_texto_id = d.id)
        ORDER BY c.denominacao, d.fonte, d.dt_referencia, d.chave_origem
        """
    ).fetchall()
    saida.parent.mkdir(parents=True, exist_ok=True)
    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["chave_origem", "cd_cvm", "companhia", "fonte", "categoria", "tipo", "secao", "titulo",
                           "dt_referencia", "paginas", "caracteres", "trechos", "inicio"])
        escritor.writerows(linhas)
    print(f"{len(linhas)} documentos listados em {saida} ({saida.stat().st_size / 1e6:.1f} MB)")
    return 0


def _executar_avaliacao(conn, args) -> int:
    from .avaliacao import (
        avaliar, carregar_conjunto, configuracoes_padrao, gerar_relatorio, gerar_revisao, grade_de_configuracoes,
    )

    perguntas = carregar_conjunto(args.conjunto)
    codificar = None
    if not args.so_palavras:
        from .codificador import Codificador, CodificadorIndisponivel

        try:
            print("Carregando o modelo de embeddings...", flush=True)
            codificar = Codificador().codificar
        except CodificadorIndisponivel as erro:
            print(f"{erro}\nAvaliando somente a busca por palavras.")
    print(f"Avaliando {len(perguntas)} perguntas...", flush=True)
    inicio = time.monotonic()

    def avancar(feitas: int, total: int) -> None:
        if feitas % 10 == 0 or feitas == total:
            print(f"  {feitas} de {total} perguntas ({time.monotonic() - inicio:.0f} s)", flush=True)

    configuracoes = grade_de_configuracoes() if args.grade else configuracoes_padrao(args.candidatos, args.constante)
    respostas = avaliar(conn, perguntas, codificar, configuracoes=configuracoes,
                        filtrar_companhia=not args.sem_filtro, ao_avancar=avancar)
    parametros = {
        "configurações": len({r.modo for r in respostas}),
        "filtro por companhia": "não" if args.sem_filtro else "sim",
        "trechos quase iguais": "agrupados pelo texto inteiro, preferindo o ano citado na pergunta",
    }
    saida = Path(args.saida)
    resumo = gerar_relatorio(respostas, args.meta, parametros, saida, saida.with_suffix(".csv"))
    if not args.grade:      # a grade testa dezenas de regulagens; só a avaliação padrão entra no histórico
        from ..agentes import rodadas

        rodadas.gravar(conn, "busca", len(perguntas), {"meta": args.meta, "configuracoes": resumo})
    print()
    for modo, medidas in resumo.items():
        print(f"{modo[:58]:58s} Recall@5 {medidas['recall@5']:.0%}  Recall@10 {medidas['recall@10']:.0%}  "
              f"MRR@10 {medidas['mrr@10']:.2f}  {medidas['segundos']:.2f} s por pergunta")
    print(f"\nRelatório gravado em {saida} e detalhes em {saida.with_suffix('.csv')}")
    if args.revisao:
        hibrida = [c.nome for c in configuracoes_padrao(args.candidatos, args.constante) if c.modo == "hibrida"][-1]
        if hibrida in resumo:
            destino = saida.with_name(saida.stem + "_revisao.md")
            quantidade = gerar_revisao(respostas, hibrida, destino)
            print(f"Texto dos resultados de {quantidade} perguntas erradas gravado em {destino}")
    return 0


def _executar_busca(conn, args) -> int:
    from .busca import Filtros, buscar, identificar_companhias

    filtros = Filtros(
        fontes=args.fonte, categorias=args.categoria,
        data_inicial=dt.date.fromisoformat(args.de) if args.de else None,
        data_final=dt.date.fromisoformat(args.ate) if args.ate else None,
    )
    if args.companhia:
        companhias = identificar_companhias(conn, args.companhia)
        if not companhias:
            print(f"Nenhuma companhia com documentos encontrada para: {', '.join(args.companhia)}")
            return 1
        filtros.companhias = [identificador for identificador, _ in companhias]
        print("Companhias: " + "; ".join(nome for _, nome in companhias))

    vetor = None
    if args.modo != "textual":
        from .codificador import Codificador, CodificadorIndisponivel

        try:
            print("Carregando o modelo de embeddings (na primeira vez ele é baixado, cerca de 2,3 GB)...", flush=True)
            inicio = time.monotonic()
            codificador = Codificador()
            carga = time.monotonic() - inicio
            inicio = time.monotonic()
            vetor = codificador.codificar(args.consulta)
            print(f"Modelo carregado em {carga:.0f} s; pergunta codificada em {time.monotonic() - inicio:.2f} s.", flush=True)
        except CodificadorIndisponivel as erro:
            if args.modo in ("hibrida", "vetorial"):
                print(erro)
                return 1
            print("Modelo de embeddings não instalado: usando somente a busca por palavras.")
    so_significado = args.modo == "vetorial"
    modo = "por palavras" if vetor is None else "por significado" if so_significado else "híbrida (palavras e significado)"
    inicio = time.monotonic()
    resultados = buscar(conn, args.consulta, vetor=vetor, filtros=filtros, limite=args.k,
                        por_palavras=not so_significado)
    segundos = time.monotonic() - inicio
    print(f"Busca {modo}: {len(resultados)} trechos para \"{args.consulta}\" em {segundos:.2f} s\n")
    for numero, r in enumerate(resultados, start=1):
        posicoes = []
        if r.posicao_textual:
            posicoes.append(f"palavras #{r.posicao_textual}")
        if r.posicao_vetorial:
            posicoes.append(f"significado #{r.posicao_vetorial}")
        if r.posicao_titulo:
            posicoes.append(f"título #{r.posicao_titulo}")
        data = r.dt_referencia.isoformat() if r.dt_referencia else "sem data"
        pagina = f", página {r.pagina}" if r.pagina else ""
        print(f"{numero}. {r.companhia} | {r.categoria or r.fonte} | {data}{pagina}")
        print(f"   {r.titulo[:110]}")
        print(f"   Posição: {', '.join(posicoes)}" + (
            f" | {r.semelhantes_omitidos} trechos quase iguais omitidos" if r.semelhantes_omitidos else ""))
        print(f"   {' '.join(r.texto.split())[:args.caracteres]}")
        if r.link:
            print(f"   {r.link}")
        print()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="empresometro.documentos", description="Coleta de documentos")
    comandos = parser.add_subparsers(dest="comando", required=True)
    coletar = comandos.add_parser("coletar", help="baixa, extrai e segmenta os documentos do piloto")
    coletar.add_argument("--companhias", type=Path, default=Path("docs/documentos/piloto.csv"))
    coletar.add_argument("--fontes", nargs="+", default=["parecer", "ipe", "fre"], choices=["parecer", "ipe", "fre"])
    coletar.add_argument("--anos", nargs="+", type=int)
    coletar.add_argument("--ano-inicial", type=int, default=2021)
    coletar.add_argument("--ano-final", type=int, default=dt.date.today().year)
    coletar.add_argument("--limite", type=int, help="máximo de itens por fonte e ano (para testes)")
    coletar.add_argument("--bruto", type=Path, default=Path("data/raw/documentos"))
    coletar.add_argument("--saida", type=Path, default=Path("docs/documentos/relatorio_coleta.md"))
    exportar = comandos.add_parser("exportar-trechos", help="grava os trechos sem vetor para o Colab")
    exportar.add_argument("--saida", type=Path, default=Path("data/embeddings/trechos.csv.gz"))
    exportar.add_argument("--todos", action="store_true", help="exporta também os trechos que já têm vetor")
    importar = comandos.add_parser("importar-embeddings", help="carrega os vetores gerados no Colab")
    importar.add_argument("--arquivo", type=Path, default=Path("data/embeddings/embeddings.npz"))
    importar.add_argument("--modelo", default=MODELO_PADRAO)
    importar.add_argument("--sem-indice", action="store_true", help="não cria o índice de vizinhança")
    relatorio = comandos.add_parser("relatorio", help="gera o relatório da coleta")
    relatorio.add_argument("--saida", type=Path, default=Path("docs/documentos/relatorio_coleta.md"))
    catalogo = comandos.add_parser("exportar-catalogo", help="lista os documentos coletados, sem o texto completo")
    catalogo.add_argument("--saida", default="docs/documentos/catalogo_piloto.csv")

    avaliacao = comandos.add_parser("avaliar", help="mede a busca com o conjunto de perguntas de referência")
    avaliacao.add_argument("--conjunto", default="docs/avaliacao/conjunto_piloto.json")
    avaliacao.add_argument("--saida", default="docs/avaliacao/relatorio_piloto.md")
    avaliacao.add_argument("--meta", type=float, default=0.85, help="Recall@5 esperado (padrão: 0,85)")
    avaliacao.add_argument("--candidatos", type=int, default=20, help="trechos por lista antes da fusão")
    avaliacao.add_argument("--constante", type=int, default=60, help="constante da fusão por posição")
    avaliacao.add_argument("--sem-filtro", action="store_true", help="não restringe a busca à companhia da pergunta")
    avaliacao.add_argument("--so-palavras", action="store_true", help="avalia só a busca por palavras")
    avaliacao.add_argument("--revisao", action="store_true",
                           help="grava o texto dos 5 primeiros resultados das perguntas erradas, para revisar o gabarito")
    avaliacao.add_argument("--grade", action="store_true",
                           help="compara várias regulagens da busca híbrida (candidatos, constante e peso do significado)")

    busca = comandos.add_parser("buscar", help="procura trechos por palavras e por significado")
    busca.add_argument("consulta", help="a pergunta ou as palavras procuradas")
    busca.add_argument("--companhia", action="append", help="código CVM, CNPJ ou parte do nome; pode repetir")
    busca.add_argument("--fonte", action="append", choices=["IPE", "FRE", "PARECER"], help="pode repetir")
    busca.add_argument("--categoria", action="append", help="por exemplo: 'Fato Relevante'; pode repetir")
    busca.add_argument("--de", help="data de referência inicial (AAAA-MM-DD)")
    busca.add_argument("--ate", help="data de referência final (AAAA-MM-DD)")
    busca.add_argument("--k", type=int, default=5, help="quantidade de trechos no resultado")
    busca.add_argument("--caracteres", type=int, default=300, help="tamanho do trecho exibido")
    busca.add_argument("--modo", choices=["auto", "textual", "vetorial", "hibrida"], default="auto",
                       help="textual: só palavras; vetorial: só significado; hibrida: as duas (padrão quando há modelo)")
    args = parser.parse_args(argv)

    conn = conectar()
    conn.autocommit = True
    try:
        eventos = None
        if args.comando == "buscar":
            return _executar_busca(conn, args)
        if args.comando == "avaliar":
            return _executar_avaliacao(conn, args)
        if args.comando == "exportar-catalogo":
            return _exportar_catalogo(conn, Path(args.saida))
        if args.comando == "exportar-trechos":
            total = exportar_trechos(conn, args.saida, somente_pendentes=not args.todos)
            megabytes = args.saida.stat().st_size / 1e6
            print(f"{total} trechos exportados para {args.saida} ({megabytes:.1f} MB)")
            return 0
        if args.comando == "importar-embeddings":
            print(f"Importando vetores de {args.arquivo}...")
            print(f"Resultado: {importar_embeddings(conn, args.arquivo, args.modelo)}")
            if not args.sem_indice:
                print("Criando o índice de vizinhança (pode levar alguns minutos)...")
                criar_indice(conn)
            print(f"Situação: {situacao(conn)}")
            return 0
        if args.comando == "coletar":
            piloto = ler_piloto(args.companhias)
            anos = args.anos or list(range(args.ano_inicial, args.ano_final + 1))
            progresso = Progresso()
            print(f"Coletando documentos de {len(piloto)} companhias, anos {anos[0]} a {anos[-1]}.")
            if "parecer" in args.fontes:
                coletar_pareceres(conn, piloto, anos, progresso, args.limite)
            if "ipe" in args.fontes:
                coletar_ipe(conn, piloto, anos, args.bruto, progresso, args.limite)
            if "fre" in args.fontes:
                coletar_fre(conn, piloto, anos, args.bruto, progresso, args.limite)
            eventos = progresso.eventos
            print(f"Coleta concluída: {len(eventos)} itens processados nesta execução.")
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(gerar_relatorio_coleta(conn, eventos), encoding="utf-8")
        print(f"Relatório gravado em {args.saida}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
