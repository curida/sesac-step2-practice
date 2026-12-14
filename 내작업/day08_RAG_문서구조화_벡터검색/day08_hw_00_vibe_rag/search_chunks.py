"""Search the youth-welfare Chroma collection with optional section filters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.documents import Document

from store_chunks import load_vector_store

ROOT = Path(__file__).resolve().parent
OUTPUT_PATH = ROOT / "outputs" / "youth_welfare_2026_search_results.jsonl"
TOP_K = 3

EVALUATION_QUESTIONS = [
    (
        1,
        "국민취업지원제도 Ⅰ유형에서 부양가족이 없는 참여자가 받는 구직촉진수당은 한 달에 얼마입니까?",
        "고용지원",
    ),
    (
        2,
        "국민내일배움카드로 훈련을 받을 때 근로장려금 수급자는 훈련비를 최대 몇 퍼센트까지 지원받습니까?",
        "고용지원",
    ),
    (3, "창업기숙사 서울센터의 정원은 몇 명입니까?", "고용지원"),
    (
        4,
        "해외일경험지원사업(WELL)으로 호주에 가면 국가별 지원금은 얼마입니까?",
        "고용지원",
    ),
    (5, "청년월세 지원으로 받을 수 있는 임대료 지원 한도는 모두 얼마입니까?", "주거지원"),
]


def search_chunks(
    query: str,
    section: str | None = None,
    k: int = TOP_K,
    vector_store: Any | None = None,
) -> list[tuple[Document, float]]:
    """Return the k closest chunks, optionally restricted to one section."""
    if k < 1:
        raise ValueError("k는 1 이상이어야 합니다.")
    if vector_store is None:
        vector_store = load_vector_store()

    metadata_filter = {"section": section} if section is not None else None
    return vector_store.similarity_search_with_score(
        query,
        k=k,
        filter=metadata_filter,
    )


def make_result_record(
    question_id: int,
    query: str,
    mode: str,
    section_filter: str | None,
    results: list[tuple[Document, float]],
) -> dict[str, Any]:
    """Serialize ranked chunks with cosine distance and similarity."""
    serialized_results = []
    for rank, (document, distance) in enumerate(results, start=1):
        serialized_results.append(
            {
                "rank": rank,
                "distance": float(distance),
                "similarity": 1.0 - float(distance),
                "page_content": document.page_content,
                "metadata": dict(document.metadata),
            }
        )
    return {
        "question_id": question_id,
        "query": query,
        "mode": mode,
        "section_filter": section_filter,
        "results": serialized_results,
    }


def run_evaluation_searches() -> list[dict[str, Any]]:
    """Run unfiltered and selected-section searches for all five questions."""
    vector_store = load_vector_store()
    records: list[dict[str, Any]] = []

    for question_id, query, section in EVALUATION_QUESTIONS:
        unfiltered = search_chunks(query, vector_store=vector_store)
        records.append(
            make_result_record(question_id, query, "unfiltered", None, unfiltered)
        )

        filtered = search_chunks(query, section=section, vector_store=vector_store)
        records.append(
            make_result_record(question_id, query, "filtered", section, filtered)
        )

    return records


def save_results(records: list[dict[str, Any]], path: Path = OUTPUT_PATH) -> None:
    """Write one JSONL record per question and search mode."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    records = run_evaluation_searches()
    save_results(records)

    filtered_records = [record for record in records if record["mode"] == "filtered"]
    filters_match = all(
        len(record["results"]) == TOP_K
        and all(
            result["metadata"].get("section") == record["section_filter"]
            for result in record["results"]
        )
        for record in filtered_records
    )

    print(f"search_batches: {len(records)}")
    print(f"top_k: {TOP_K}")
    print(f"filtered_results_match_sections: {filters_match}")
    print(f"saved_to: {OUTPUT_PATH}")

    if not filters_match:
        raise RuntimeError("일부 필터 검색 결과가 선택한 절과 일치하지 않습니다.")


if __name__ == "__main__":
    main()
