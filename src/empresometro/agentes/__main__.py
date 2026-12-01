"""Pergunta pela linha de comando, para testar os agentes sem a API.

    python -m empresometro.agentes "Como está a saúde financeira da Petrobras?"
"""

from __future__ import annotations

import argparse
import json
import sys

from ..etl.fontes import conectar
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="empresometro.agentes", description=__doc__)
    parser.add_argument("pergunta")
    parser.add_argument("--json", action="store_true", help="mostra a resposta completa em JSON")
    args = parser.parse_args(argv)
    try:
        modelo = ModeloLangChain()
    except ModeloIndisponivel as erro:
        print(erro)
        return 1
    conn = conectar()
    conn.autocommit = True
    try:
        resposta = responder(conn, modelo, args.pergunta, carregar_codificador(lambda m: print(m, flush=True)))
    except Exception as erro:  # noqa: BLE001
        # Erros do provedor do modelo (chave sem permissão, sem saldo, modelo inexistente) em uma linha.
        if type(erro).__module__.split(".")[0] in ("openai", "anthropic", "langchain_openai", "langchain_anthropic"):
            print(f"\nO provedor do modelo de linguagem ({modelo.nome}) recusou o pedido:\n  {erro}")
            return 1
        raise
    finally:
        conn.close()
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
            print(f"  [{f.id}] {f.descricao[:120]}" + (f" ({detalhe})" if detalhe else ""))
    if resposta.auditoria:
        situacao = "aprovada" if resposta.auditoria.aprovada else "com ressalvas"
        print(f"\nConferência automática: {situacao}, em {resposta.auditoria.tentativas} tentativa(s).")
    u = resposta.uso
    print(f"Modelo: {u.get('modelo')}; {u.get('chamadas')} chamadas; {u.get('tokens_entrada')} tokens de entrada "
          f"e {u.get('tokens_saida')} de saída; {u.get('segundos')} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
