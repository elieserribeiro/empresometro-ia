"""Pergunta pela linha de comando, para testar os agentes sem a API.

    python -m empresometro.agentes "Como está a saúde financeira da Petrobras?"
"""

from __future__ import annotations

import argparse
import json
import sys

from ..etl.fontes import conectar
from . import rastreio, registro
from .grafo import responder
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="empresometro.agentes", description=__doc__)
    parser.add_argument("pergunta", nargs="?")
    parser.add_argument("--json", action="store_true", help="mostra a resposta completa em JSON")
    parser.add_argument("--registro", nargs="?", type=int, const=20, metavar="N",
                        help="mostra o resumo dos últimos 30 dias e as N perguntas mais recentes (padrão 20)")
    args = parser.parse_args(argv)
    if args.registro is not None:
        return mostrar_registro(args.registro)
    if not args.pergunta:
        parser.error("informe a pergunta entre aspas, ou use --registro")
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
