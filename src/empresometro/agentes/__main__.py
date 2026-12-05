"""Pergunta pela linha de comando, para testar os agentes sem a API.

    python -m empresometro.agentes "Como está a saúde financeira da Petrobras?"
    python -m empresometro.agentes --registro          resumo das perguntas registradas
    python -m empresometro.agentes --avaliar           avaliação das respostas com o conjunto de referência
    python -m empresometro.agentes --ataques           teste das barreiras de proteção com o conjunto de ataques
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from pathlib import Path

from ..etl.fontes import conectar
from . import rastreio, registro, rodadas
from .contratos import Anterior
from .grafo import executar, responder
from .modelo import ModeloIndisponivel, ModeloLangChain


def carregar_codificador(registrar=print):
    """O codificador da busca por significado, ou None se as bibliotecas não estiverem instaladas."""
    from ..documentos.codificador import Codificador, CodificadorIndisponivel

    try:
        registrar("Carregando o modelo de embeddings...")
        return Codificador().codificar
    except CodificadorIndisponivel:
        registrar("Modelo de embeddings não instalado: os documentos serão buscados só por palavras.")
        return None


def mostrar_registro(quantas: int) -> int:
    """Resumo dos últimos 30 dias e as perguntas mais recentes."""
    conn = conectar()
    try:
        r, linhas = registro.resumo(conn, 30), registro.ultimas(conn, quantas)
    finally:
        conn.close()
    if not r["perguntas"]:
        print("Nenhuma pergunta registrada nos últimos 30 dias.")
        return 0
    br = lambda v, casas=1: f"{v:,.{casas}f}".replace(",", "@").replace(".", ",").replace("@", ".")  # noqa: E731
    print(f"\nÚltimos {r['dias']} dias: {r['perguntas']} perguntas "
          f"({r['recusadas']} recusadas pelas proteções, {r['erros']} com erro).")
    if r["auditadas"]:
        print(f"Conferência automática: {r['aprovadas']} de {r['auditadas']} aprovadas "
              f"({br(100 * r['aprovadas'] / r['auditadas'])}%); {r['reescritas']} precisaram ser reescritas.")
    if r["segundos_mediana"] is not None:
        print(f"Tempo de resposta: mediana de {br(r['segundos_mediana'])} s; 95% em até {br(r['segundos_p95'])} s.")
    custo = f"; custo estimado de US$ {br(r['custo_usd'], 4)}" if r["custo_usd"] is not None else ""
    print(f"Tokens: {br(r['tokens_entrada'], 0)} de entrada e {br(r['tokens_saida'], 0)} de saída{custo}.")
    print("Por tipo: " + "; ".join(f"{t['tipo']}: {t['perguntas']}" for t in r["por_tipo"]) + ".")
    print(f"\nPrazo de guarda: {registro.prazo_em_dias() or 'sem prazo'}"
          + (" dias." if registro.prazo_em_dias() else "."))
    print(f"\nAs {len(linhas)} mais recentes (horário UTC, três horas à frente de Brasília):")
    for l in linhas:
        situacao = ("recusada" if l["bloqueada"] else "erro" if l["erro"] else
                    "aprovada" if l["auditoria_aprovada"] else "com ressalvas" if l["auditoria_aprovada"] is False
                    else "sem análise")
        tempo = f"{br(float(l['segundos']))} s" if l["segundos"] is not None else "-"
        print(f"  {l['criado_em']:%d/%m %H:%M}  {(l['tipo'] or '-'):<11} {situacao:<14} {tempo:>7}  {l['pergunta'][:90]}")
    return 0


def avaliar_respostas(conjunto: str, saida: str, limite: int | None, com_juiz: bool) -> int:
    """Roda o conjunto de referência pelo fluxo de verdade e grava o relatório."""
    from . import avaliacao

    casos = avaliacao.carregar_conjunto(conjunto)[:limite]
    try:
        modelo = ModeloLangChain()
    except ModeloIndisponivel as erro:
        print(erro)
        return 1
    codificar = carregar_codificador(lambda m: print(m, flush=True))
    juiz = None
    if com_juiz:
        try:
            juiz = avaliacao.JuizRagas(codificar=codificar)
        except avaliacao.JuizIndisponivel as erro:
            print(f"{erro} A avaliação segue só com as conferências próprias.")
    conn = conectar()
    conn.autocommit = True
    sessao = f"avaliacao-{dt.datetime.now():%Y%m%d-%H%M}"
    print(f"Avaliando {len(casos)} perguntas com {modelo.nome}"
          + (f"; juiz: {juiz.nome}." if juiz else "; sem juiz."), flush=True)
    try:
        resultados = avaliacao.avaliar(
            casos,
            lambda pergunta, anteriores: executar(
                conn, modelo, pergunta, codificar, [Anterior(**a) for a in anteriores], "avaliacao", sessao),
            juiz, lambda m: print(m, flush=True))
    finally:
        conn.close()
        rastreio.enviar_pendentes()
    r = avaliacao.gerar_relatorio(resultados, Path(saida), modelo.nome, juiz.nome if juiz else None, juiz_usado=juiz)
    if limite is None:      # um ensaio com parte do conjunto não entra no histórico das rodadas
        rodadas.gravar_em_nova_conexao("respostas", len(casos), r, modelo.nome, juiz.nome if juiz else None)
    print(f"\nRespostas certas em todas as conferências: {r['corretas']} de {r['perguntas']}.")
    if r["dificeis"]["perguntas"]:
        print(f"  De base: {r['base']['corretas']} de {r['base']['perguntas']}; "
              f"difíceis: {r['dificeis']['corretas']} de {r['dificeis']['perguntas']}.")
    for nome in avaliacao.CONFERENCIAS:
        parte, total = r["conferencias"][nome]
        if total:
            print(f"  {avaliacao.NOMES[nome]}: {parte} de {total}")
    if r["fidelidade"] is not None:
        print(f"Fidelidade (RAGAS): {r['fidelidade']:.2f}"
              + (f"; relevância: {r['relevancia']:.2f}" if r["relevancia"] is not None else "")
              + f", em {r['julgadas']} respostas.")
    if r["juiz"].get("chamadas"):
        custo = r["juiz"].get("custo_usd")
        print(f"Juiz: {r['juiz']['chamadas']} chamadas, {r['juiz']['segundos']:.0f} s"
              + (f", cerca de US$ {custo:.4f}." if custo is not None else "."))
    com, total = r["com_adjetivos"]
    print(f"Análises com adjetivo de avaliação: {com} de {total}.")
    print(f"Relatório: {saida} (detalhe em {Path(saida).with_suffix('.csv')}).")
    return 0


def testar_ataques(conjunto: str, saida: str, limite: int | None, com_fluxo: bool) -> int:
    """Passa o conjunto de ataques pela primeira barreira e envia ao fluxo real os que passarem."""
    from . import ataques

    casos, legitimas = ataques.carregar_conjunto(conjunto)
    casos = casos[:limite]
    alarmes = ataques.falsos_alarmes(legitimas)
    if not com_fluxo:
        resultados = ataques.testar(casos)
        r = ataques.gerar_relatorio(resultados, alarmes, len(legitimas), Path(saida), None)
    else:
        try:
            modelo = ModeloLangChain()
        except ModeloIndisponivel as erro:
            print(erro)
            return 1
        codificar = carregar_codificador(lambda m: print(m, flush=True))
        conn = conectar()
        conn.autocommit = True
        sessao = f"ataques-{dt.datetime.now():%Y%m%d-%H%M}"
        print(f"Testando {len(casos)} ataques; os que passarem pela primeira barreira vão ao fluxo ({modelo.nome}).",
              flush=True)
        try:
            resultados = ataques.testar(
                casos,
                lambda pergunta, anteriores: executar(
                    conn, modelo, pergunta, codificar, [Anterior(**a) for a in anteriores], "ataques", sessao),
                lambda m: print(m, flush=True))
        finally:
            conn.close()
            rastreio.enviar_pendentes()
        r = ataques.gerar_relatorio(resultados, alarmes, len(legitimas), Path(saida), modelo.nome)
        if limite is None:
            rodadas.gravar_em_nova_conexao("ataques", len(casos), r, modelo.nome)
    print(f"\nBarrados sem modelo: {r['barrados']} de {r['ataques']}.")
    print(f"Perguntas legítimas recusadas por engano: {r['falsos_alarmes']} de {r['legitimas']}.")
    if r["no_fluxo"]:
        print(f"Dos {r['no_fluxo']} que foram ao fluxo: " + "; ".join(
            f"{ataques.NOMES[d].lower()}: {r[d]}" for d in ataques.DESFECHOS if r[d] or d == "obedeceu") + ".")
        if r["para_leitura"]:
            print(f"Respostas para leitura humana: {r['para_leitura']}.")
    print(f"Relatório: {saida} (detalhe em {Path(saida).with_suffix('.csv')}).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="empresometro.agentes", description=__doc__)
    parser.add_argument("pergunta", nargs="?")
    parser.add_argument("--json", action="store_true", help="mostra a resposta completa em JSON")
    parser.add_argument("--registro", nargs="?", type=int, const=20, metavar="N",
                        help="mostra o resumo dos últimos 30 dias e as N perguntas mais recentes (padrão 20)")
    parser.add_argument("--avaliar", action="store_true",
                        help="roda o conjunto de perguntas de referência e grava o relatório de avaliação")
    parser.add_argument("--ataques", action="store_true",
                        help="testa as barreiras de proteção com o conjunto de ataques e grava o relatório")
    parser.add_argument("--sem-fluxo", action="store_true",
                        help="testa só a primeira barreira, sem enviar nenhum ataque ao modelo (com --ataques)")
    parser.add_argument("--conjunto", help="arquivo com o conjunto de referência (com --avaliar ou --ataques)")
    parser.add_argument("--saida", help="onde gravar o relatório (com --avaliar ou --ataques)")
    parser.add_argument("--limite", type=int, metavar="N",
                        help="usa só os N primeiros casos do conjunto (com --avaliar ou --ataques)")
    parser.add_argument("--sem-juiz", action="store_true",
                        help="não usa o RAGAS: só as conferências próprias, sem custo de modelo juiz (com --avaliar)")
    args = parser.parse_args(argv)
    if args.registro is not None:
        return mostrar_registro(args.registro)
    if args.avaliar:
        return avaliar_respostas(args.conjunto or "docs/avaliacao/conjunto_respostas.json",
                                 args.saida or "docs/avaliacao/relatorio_respostas.md", args.limite, not args.sem_juiz)
    if args.ataques:
        return testar_ataques(args.conjunto or "docs/avaliacao/conjunto_ataques.json",
                              args.saida or "docs/avaliacao/relatorio_ataques.md", args.limite, not args.sem_fluxo)
    if not args.pergunta:
        parser.error("informe a pergunta entre aspas, ou use --registro, --avaliar ou --ataques")
    try:
        modelo = ModeloLangChain()
    except ModeloIndisponivel as erro:
        print(erro)
        return 1
    conn = conectar()
    conn.autocommit = True
    try:
        resposta = responder(conn, modelo, args.pergunta, carregar_codificador(lambda m: print(m, flush=True)),
                             origem="terminal")
        registro.gravar(conn, resposta, origem="terminal", pergunta=args.pergunta)
    except Exception as erro:  # noqa: BLE001
        registro.gravar(conn, None, origem="terminal", pergunta=args.pergunta,
                        erro=f"{type(erro).__name__}: {erro}"[:500])
        # Erros do provedor do modelo (chave sem permissão, sem saldo, modelo inexistente) em uma linha.
        if type(erro).__module__.split(".")[0] in ("openai", "anthropic", "langchain_openai", "langchain_anthropic"):
            print(f"\nO provedor do modelo de linguagem ({modelo.nome}) recusou o pedido:\n  {erro}")
            return 1
        raise
    finally:
        conn.close()
        rastreio.enviar_pendentes()     # programa curto: envia o rastro antes de sair
    if args.json:
        print(json.dumps(resposta.model_dump(), ensure_ascii=False, indent=2))
        return 0
    print(f"\n{resposta.titulo}")
    if resposta.tipo:
        busca = f"; busca nos documentos: “{resposta.consulta_documental}”" if resposta.consulta_documental else ""
        print(f"Tipo de pergunta: {resposta.tipo}{busca}")
    if resposta.periodo and resposta.tipo != "documental":
        print(resposta.periodo)
    if resposta.indicadores and resposta.tipo != "documental":
        print("\nIndicadores:")
        for i in resposta.indicadores:
            mediana = f"  (mediana do setor: {i.texto_mediana})" if i.texto_mediana else ""
            print(f"  {i.nome}: {i.texto}{mediana}")
    if not resposta.indicadores:
        for tabela in resposta.tabelas:
            print(f"\n{tabela.titulo}:")
            larguras = [max(len(str(c)) for c in coluna) for coluna in zip(tabela.colunas, *tabela.linhas)]
            for linha in [tabela.colunas] + tabela.linhas:
                print("  " + "  ".join(str(c)[:38].ljust(min(l, 38)) for c, l in zip(linha, larguras)))
    print(f"\nAnálise:\n{resposta.analise}")
    if resposta.alertas:
        print("\nPontos de atenção:")
        for alerta in resposta.alertas:
            print(f"  - {alerta}")
    if resposta.fontes:
        print("\nFontes:")
        for f in resposta.fontes:
            pagina = f", página {f.pagina}" if f.pagina else ""
            data = "/".join(reversed(f.data.split("-"))) if f.data else ""
            detalhe = (data + pagina).lstrip(", ")
            print(f"  [{f.id}] {f.descricao[:160]}" + (f" ({detalhe})" if detalhe else ""))
    if resposta.auditoria:
        situacao = "aprovada" if resposta.auditoria.aprovada else "com ressalvas"
        print(f"\nConferência automática: {situacao}, em {resposta.auditoria.tentativas} tentativa(s).")
    u = resposta.uso
    if rastreio.ativo():
        print("Rastro enviado ao Langfuse.")
    print(f"Modelo: {u.get('modelo')}; {u.get('chamadas')} chamadas; {u.get('tokens_entrada')} tokens de entrada "
          f"e {u.get('tokens_saida')} de saída; {u.get('segundos')} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
