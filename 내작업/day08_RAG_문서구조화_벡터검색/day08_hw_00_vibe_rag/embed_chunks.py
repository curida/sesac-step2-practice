"""Create the Bekko embeddings object and verify normalized output."""

from __future__ import annotations

import math

from langchain_huggingface import HuggingFaceEmbeddings

MODEL_NAME = "hotchpotch/bekko-embedding-v1-a25m"


def load_embeddings() -> HuggingFaceEmbeddings:
    """Return the Bekko embedding model with L2-normalized vectors enabled."""
    return HuggingFaceEmbeddings(
        model_name=MODEL_NAME,
        encode_kwargs={"normalize_embeddings": True},
    )


if __name__ == "__main__":
    embeddings = load_embeddings()
    vector = embeddings.embed_query("청년 주거 지원 정보를 찾고 싶습니다.")
    vector_norm = math.sqrt(sum(value * value for value in vector))

    print(f"model: {MODEL_NAME}")
    print(f"dimensions: {len(vector)}")
    print(f"vector_norm: {vector_norm:.6f}")
