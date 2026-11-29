"""Transforma a pergunta em vetor, com o mesmo modelo usado nos trechos (BGE-M3).

O modelo é pesado (cerca de 2 GB) e só é carregado quando a busca por significado é
pedida. As bibliotecas necessárias ficam no extra opcional `busca` do projeto:

    pip install ".[busca]"
"""

from __future__ import annotations

from .embeddings import DIMENSOES, MODELO_PADRAO

COMPRIMENTO_MAXIMO = 512


class CodificadorIndisponivel(RuntimeError):
    """As bibliotecas do modelo de embeddings não estão instaladas neste ambiente."""


class Codificador:
    """Carrega o modelo uma vez e codifica perguntas com a mesma normalização dos trechos."""

    def __init__(self, modelo: str = MODELO_PADRAO, dispositivo: str | None = None):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as erro:
            raise CodificadorIndisponivel(
                "A busca por significado precisa da biblioteca sentence-transformers. "
                'Instale com: pip install ".[busca]"'
            ) from erro
        self.nome = modelo
        # Pede só o arquivo de pesos no formato safetensors; sem isso a biblioteca baixa o
        # mesmo modelo em dois formatos e o volume ocupa o dobro.
        self._modelo = SentenceTransformer(modelo, device=dispositivo, model_kwargs={"use_safetensors": True})
        self._modelo.max_seq_length = COMPRIMENTO_MAXIMO
        medir = getattr(self._modelo, "get_embedding_dimension", None) or self._modelo.get_sentence_embedding_dimension
        dimensoes = medir()
        if dimensoes != DIMENSOES:
            raise ValueError(f"O modelo {modelo} gera vetores de {dimensoes} números; o banco espera {DIMENSOES}.")

    def codificar(self, pergunta: str) -> list[float]:
        vetor = self._modelo.encode([pergunta], normalize_embeddings=True, convert_to_numpy=True)[0]
        return [float(v) for v in vetor]
