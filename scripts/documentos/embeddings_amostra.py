"""Gera vetores para uma amostra de trechos, sem GPU, para validar a busca híbrida no GitHub Actions.

O caminho normal dos vetores é o notebook do Colab. Este script existe só para o teste
automático: lê o arquivo exportado, codifica os primeiros trechos e grava o .npz no mesmo
formato do notebook.
"""

from __future__ import annotations

import csv
import gzip
import sys
import time
from pathlib import Path

import numpy as np

csv.field_size_limit(10**9)


def main(entrada: str, saida: str, limite: str = "300") -> int:
    from sentence_transformers import SentenceTransformer

    with gzip.open(entrada, "rt", encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    # Espalha a amostra pelo arquivo, para pegar documentos de tipos diferentes.
    passo = max(1, len(linhas) // int(limite))
    amostra = linhas[::passo][: int(limite)]
    modelo = SentenceTransformer("BAAI/bge-m3", device="cpu")
    modelo.max_seq_length = 512
    inicio = time.monotonic()
    vetores = modelo.encode(
        [l["texto"] for l in amostra], batch_size=8, normalize_embeddings=True, convert_to_numpy=True,
        show_progress_bar=False,
    )
    segundos = time.monotonic() - inicio
    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    np.savez(saida, ids=np.array([int(l["id"]) for l in amostra], dtype="int64"), embeddings=vetores.astype("float16"))
    print(f"{len(amostra)} de {len(linhas)} trechos codificados em {segundos:.0f} s ({len(amostra) / segundos:.1f} por segundo, sem GPU)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
