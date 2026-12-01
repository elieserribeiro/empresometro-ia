"""Formatação de valores para leitura em português. Os números da resposta saem daqui, não do modelo."""

from __future__ import annotations

from decimal import Decimal


def _br(numero: float, casas: int) -> str:
    texto = f"{numero:,.{casas}f}"
    return texto.replace(",", "@").replace(".", ",").replace("@", ".")


def formatar(valor: Decimal | float | None, unidade: str) -> str:
    """12.8 e '%' viram '12,8%'; 4.2e9 e 'R$' viram 'R$ 4,20 bilhões'; 1.74 e 'x' viram '1,74x'."""
    if valor is None:
        return "não disponível"
    v = float(valor)
    if unidade == "%":
        return f"{_br(v, 1)}%"
    if unidade == "x":
        return f"{_br(v, 2)}x"
    sinal, modulo = ("-" if v < 0 else ""), abs(v)
    if modulo >= 1e9:
        numero, nome = modulo / 1e9, ("bilhão" if round(modulo / 1e9, 2) < 2 else "bilhões")
    elif modulo >= 1e6:
        numero, nome = modulo / 1e6, ("milhão" if round(modulo / 1e6, 2) < 2 else "milhões")
    elif modulo >= 1e3:
        numero, nome = modulo / 1e3, "mil"
    else:
        return f"{sinal}R$ {_br(modulo, 2)}"
    return f"{sinal}R$ {_br(numero, 2)} {nome}"
