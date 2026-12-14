"""Chunk stage-1 elements while preserving their page and section metadata."""

from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path

from langchain_core.documents import Document

ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "outputs" / "youth_welfare_2026_elements.jsonl"
OUTPUT_PATH = ROOT / "outputs" / "youth_welfare_2026_chunks.jsonl"
TABLE_CHUNK_TARGET = 1000


def load_documents(path: Path = INPUT_PATH) -> list[Document]:
    """Load one LangChain Document from each stage-1 JSONL record."""
    documents: list[Document] = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if "page_content" not in record or "metadata" not in record:
                raise ValueError(f"필수 필드가 없습니다: {path.name}:{line_number}")
            documents.append(
                Document(
                    page_content=record["page_content"],
                    metadata=dict(record["metadata"]),
                )
            )
    return documents


def split_table_when_rows_are_clear(
    document: Document, max_chars: int = TABLE_CHUNK_TARGET
) -> list[str] | None:
    """Split an oversized table only when each row is explicit in the parsed text.

    The first pipe-delimited line is treated as the table header. All following
    non-empty lines must also contain an explicit column delimiter; otherwise
    row boundaries are ambiguous and the caller keeps the whole table intact.
    """
    lines = [line.rstrip() for line in document.page_content.splitlines() if line.strip()]
    header_index = next(
        (index for index, line in enumerate(lines) if " | " in line), None
    )
    if header_index is None:
        return None

    header = lines[: header_index + 1]
    rows = lines[header_index + 1 :]
    if not rows or any(" | " not in row for row in rows):
        return None

    header_text = "\n".join(header)
    if len(header_text) >= max_chars:
        return None

    chunks: list[str] = []
    current_rows: list[str] = []
    for row in rows:
        candidate_rows = [*current_rows, row]
        candidate = "\n".join([*header, *candidate_rows])
        if len(candidate) > max_chars:
            if not current_rows:
                return None
            chunks.append("\n".join([*header, *current_rows]))
            current_rows = [row]
            if len("\n".join([*header, row])) > max_chars:
                return None
        else:
            current_rows = candidate_rows

    if current_rows:
        chunks.append("\n".join([*header, *current_rows]))
    return chunks if len(chunks) > 1 else None


def make_chunks(
    documents: list[Document], max_table_chars: int = TABLE_CHUNK_TARGET
) -> tuple[list[Document], list[int]]:
    """Keep each element intact; split only unambiguous oversized table rows."""
    chunks: list[Document] = []
    kept_long_table_pages: list[int] = []

    for document in documents:
        if (
            document.metadata.get("element_type") == "table"
            and len(document.page_content) > max_table_chars
        ):
            table_parts = split_table_when_rows_are_clear(document, max_table_chars)
            if table_parts is None:
                chunks.append(document)
                page = document.metadata.get("page")
                if isinstance(page, int):
                    kept_long_table_pages.append(page)
                continue

            total = len(table_parts)
            for part_number, content in enumerate(table_parts, start=1):
                metadata = dict(document.metadata)
                metadata["chunk_part"] = part_number
                metadata["chunk_total"] = total
                chunks.append(Document(page_content=content, metadata=metadata))
        else:
            chunks.append(document)

    return chunks, kept_long_table_pages


def save_jsonl(documents: list[Document], path: Path = OUTPUT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for document in documents:
            record = {
                "page_content": document.page_content,
                "metadata": document.metadata,
            }
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    elements = load_documents()
    chunks, kept_long_table_pages = make_chunks(elements)
    save_jsonl(chunks)

    counts = Counter(document.metadata.get("element_type", "unknown") for document in chunks)
    longest = max(chunks, key=lambda document: len(document.page_content))
    longest_metadata = longest.metadata
    print(f"입력 요소: {len(elements)} / 출력 청크: {len(chunks)}")
    print(f"유형별 청크 수: {json.dumps(dict(sorted(counts.items())), ensure_ascii=False)}")
    print(
        "청크 길이(문자): "
        f"최소 {min(map(lambda item: len(item.page_content), chunks))}, "
        f"중앙값 {statistics.median(len(item.page_content) for item in chunks)}, "
        f"최대 {len(longest.page_content)}"
    )
    print(
        "가장 긴 청크: "
        f"원본 {longest_metadata.get('page')}쪽 / "
        f"{longest_metadata.get('section')} / "
        f"{longest_metadata.get('title')} / "
        f"{longest_metadata.get('element_type')}"
    )

    table_sample = next(
        (
            document
            for document in chunks
            if document.metadata.get("element_type") == "table"
            and document.metadata.get("page") == 26
        ),
        None,
    )
    if table_sample:
        metadata = table_sample.metadata
        print(
            "표 청크 예시: "
            f"원본 {metadata['page']}쪽 / PDF {metadata['pdf_page']}쪽 / "
            f"{metadata['section']} / {metadata['title']} / "
            f"{len(table_sample.page_content)}자"
        )
        print(table_sample.page_content)

    if kept_long_table_pages:
        pages = sorted(set(kept_long_table_pages))
        print(
            "행 경계가 불명확해 표 전체를 유지한 원본 쪽: "
            + ", ".join(map(str, pages))
        )
    print(f"저장: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
