"""Parse the youth welfare PDF into page- and element-aware LangChain Documents."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pdfplumber
from langchain_core.documents import Document

ROOT = Path(__file__).resolve().parent
PDF_PATH = ROOT / "data" / "youth_welfare_2026.pdf"
OUTPUT_PATH = ROOT / "outputs" / "youth_welfare_2026_elements.jsonl"
FOOTER_HEIGHT = 55
HEADER_HEIGHT = 190

CATEGORY_RE = re.compile(r"(?:[가-힣]+지원|주거대출)")
FIELD_RE = re.compile(r"^\s*(Ⅰ\s*(?:대상|내용|방법|문의|지원가능\s*주택))\s*(.*)$")
UPDATE_RE = re.compile(r"(?:✔\s*)?2026년[,，]?\s*이렇게\s*달라집니다")


def normalize_text(text: str) -> str:
    """Trim blank edges and normalize repeated blank lines without flattening content."""
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    compact: list[str] = []
    for line in lines:
        if line.strip() or not compact or compact[-1].strip():
            compact.append(line)
    return "\n".join(compact).strip()


def printed_page_number(page: Any) -> int:
    """Read the printed page number from the page footer, not the PDF index."""
    footer = page.crop(
        (0, max(0, page.height - FOOTER_HEIGHT), page.width, page.height)
    ).extract_text() or ""
    candidates = re.findall(r"(?<!\d)\d{1,3}(?!\d)", footer)
    if not candidates:
        raise ValueError(f"인쇄된 원본 쪽 번호를 꼬리말에서 찾지 못했습니다: {footer!r}")
    return int(candidates[0])


def heading_from_page(page: Any) -> tuple[str | None, str | None]:
    """Read a new category and service title from the page's printed heading."""
    header = page.crop((0, 0, page.width, HEADER_HEIGHT)).extract_text() or ""
    lines = [line.strip() for line in header.splitlines() if line.strip()]
    section_index = next(
        (i for i, line in enumerate(lines) if CATEGORY_RE.fullmatch(line)), None
    )
    if section_index is None:
        return None, None
    title_lines = [
        line for line in lines[section_index + 1 :] if not re.fullmatch(r"\d+", line)
    ]
    title = " ".join(title_lines).strip()
    return lines[section_index], title or None


def find_tables(page: Any) -> list[Any]:
    """Keep substantial grid tables and ignore decorative page-wide rectangles."""
    accepted: list[Any] = []
    page_area = page.width * page.height
    for table in page.find_tables():
        x0, top, x1, bottom = table.bbox
        rows = table.rows
        columns = max((len(row.cells) for row in rows), default=0)
        area_ratio = ((x1 - x0) * (bottom - top)) / page_area
        if len(rows) < 2 or columns < 2 or area_ratio >= 0.7:
            continue
        text = normalize_text(page.crop(table.bbox).extract_text(layout=True) or "")
        if len(text) < 20:
            continue
        accepted.append(table)
    return accepted


def table_field(page: Any, table: Any) -> str:
    """Use the nearest preceding field label as a table's type when available."""
    _, _, _, bottom = table.bbox
    preceding = page.crop((0, 0, page.width, bottom)).extract_text() or ""
    labels = re.findall(r"Ⅰ\s*(대상|내용|방법|문의|지원가능\s*주택)", preceding)
    return labels[-1] if labels else None


def table_text(page: Any, table: Any, tables: list[Any]) -> str:
    """Serialize cells and include nearby labels that define a nested table."""
    rows = table.extract()
    geometry_rows = table.rows
    if not rows:
        return ""

    column_count = max(map(len, rows), default=0)
    fullest_row = max(
        geometry_rows,
        key=lambda row: sum(cell is not None for cell in row.cells),
        default=None,
    )
    if fullest_row is None:
        return ""

    cell_boxes = [cell for cell in fullest_row.cells if cell is not None]
    x_edges = sorted({edge for cell in cell_boxes for edge in (cell[0], cell[2])})
    can_recover_missing_cells = len(x_edges) == column_count + 1
    extracted_rows: list[list[str]] = []

    for row_index, row in enumerate(rows):
        geometry = geometry_rows[row_index]
        row_boxes = [cell for cell in geometry.cells if cell is not None]
        if not row_boxes:
            continue
        row_top = min(cell[1] for cell in row_boxes)
        row_bottom = max(cell[3] for cell in row_boxes)
        values: list[str] = []

        for column_index in range(column_count):
            value = row[column_index] if column_index < len(row) else None
            if (
                not (value or "").strip()
                and can_recover_missing_cells
                and column_index + 1 < len(x_edges)
            ):
                value = page.crop(
                    (x_edges[column_index], row_top, x_edges[column_index + 1], row_bottom)
                ).extract_text() or ""
            values.append(re.sub(r"\s+", " ", value or "").strip())

        if any(values):
            extracted_rows.append(values)

    if (
        len(extracted_rows) == 2
        and all(extracted_rows[0])
        and all(
            re.fullmatch(r"[\d,.]+\s*(?:만\s*)?(?:원|%)", value)
            for value in extracted_rows[1]
        )
    ):
        lines = [
            f"{label}: {amount}"
            for label, amount in zip(extracted_rows[0], extracted_rows[1])
        ]
    else:
        lines = [" | ".join(row).strip(" |") for row in extracted_rows]
    content = "\n".join(lines)
    _, table_top, _, _ = table.bbox
    previous_bottom = max(
        (other.bbox[3] for other in tables if other is not table and other.bbox[3] <= table_top),
        default=HEADER_HEIGHT,
    )
    caption_top = max(HEADER_HEIGHT, previous_bottom)
    caption = ""
    if caption_top < table_top:
        caption = page.crop((0, caption_top, page.width, table_top)).extract_text() or ""
        caption = re.sub(r"\s+", " ", normalize_text(caption)).strip()
        if len(caption) > 80 or not caption.startswith("※"):
            caption = ""

    return f"{caption}\n{content}" if caption else content


def outside_table_text(page: Any, tables: list[Any], has_new_heading: bool) -> str:
    boxes = [table.bbox for table in tables]

    def keep(obj: dict[str, Any]) -> bool:
        if obj.get("object_type") != "char":
            return True
        middle_x = (obj["x0"] + obj["x1"]) / 2
        middle_y = (obj["top"] + obj["bottom"]) / 2
        if middle_y >= page.height - FOOTER_HEIGHT:
            return False
        if has_new_heading and middle_y < HEADER_HEIGHT:
            return False
        return not any(
            x0 <= middle_x <= x1 and top <= middle_y <= bottom
            for x0, top, x1, bottom in boxes
        )

    return normalize_text(page.filter(keep).extract_text() or "")


def make_metadata(
    source: Path,
    page_number: int,
    pdf_page: int,
    section: str,
    title: str,
    element_type: str,
    element_index: int,
    field: str | None = None,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "source": source.name,
        "page": page_number,
        "pdf_page": pdf_page,
        "section": section,
        "title": title,
        "element_type": element_type,
        "element_index": element_index,
    }
    if field:
        metadata["field"] = field
    return metadata


def split_faq(text: str, page_number: int, pdf_page: int, section: str, title: str, source: Path) -> list[Document]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    questions: list[tuple[str, list[str]]] = []
    current_question: str | None = None
    current_answer: list[str] = []
    for line in lines:
        if line == "자주 하는 질문":
            continue
        if line.endswith("?"):
            if current_question is not None:
                questions.append((current_question, current_answer))
            current_question = line
            current_answer = []
        elif current_question is not None:
            current_answer.append(line)
    if current_question is not None:
        questions.append((current_question, current_answer))

    docs = []
    for i, (question, answer_lines) in enumerate(questions, 1):
        content = "\n".join([question, *answer_lines]).strip()
        if content:
            docs.append(
                Document(
                    page_content=content,
                    metadata=make_metadata(
                        source, page_number, pdf_page, section, title, "faq", i, "FAQ"
                    ),
                )
            )
    return docs


def split_fields(text: str, page_number: int, pdf_page: int, section: str, title: str, source: Path) -> list[Document]:
    docs: list[Document] = []
    current_field = "이어지는 내용"
    current_type = "text"
    current_lines: list[str] = []

    def flush() -> None:
        content = normalize_text("\n".join(current_lines))
        if content:
            docs.append(
                Document(
                    page_content=content,
                    metadata=make_metadata(
                        source,
                        page_number,
                        pdf_page,
                        section,
                        title,
                        current_type,
                        len(docs) + 1,
                        current_field,
                    ),
                )
            )

    for line in text.splitlines():
        update_match = UPDATE_RE.search(line)
        if update_match:
            flush()
            current_lines = [line.strip()]
            current_field = "2026년 변경사항"
            current_type = "notice"
            continue
        field_match = FIELD_RE.match(line)
        if field_match:
            flush()
            current_field = re.sub(r"\s+", "", field_match.group(1))
            current_type = "text"
            remainder = field_match.group(2).strip()
            table_header = re.fullmatch(
                r"(구분|사업명)\s+(훈련비\s+지원율|지원대상|지원내용|신청방법|유형|세부\s*지원내용)",
                remainder,
            )
            if table_header:
                current_type = "table"
                current_lines = [f"{table_header.group(1)} | {table_header.group(2)}"]
            else:
                current_lines = [remainder] if remainder else []
            continue
        table_header = re.fullmatch(
            r"(구분|사업명)\s+(훈련비\s+지원율|지원대상|지원내용|신청방법|유형|세부\s*지원내용)",
            line.strip(),
        )
        if table_header:
            flush()
            current_type = "table"
            current_lines = [f"{table_header.group(1)} | {table_header.group(2)}"]
        else:
            current_lines.append(line)
    flush()
    return docs


def parse_pdf(pdf_path: Path = PDF_PATH) -> list[Document]:
    documents: list[Document] = []
    current_section: str | None = None
    current_title: str | None = None

    with pdfplumber.open(pdf_path) as pdf:
        for pdf_page, page in enumerate(pdf.pages, start=1):
            page_number = printed_page_number(page)
            new_section, new_title = heading_from_page(page)
            has_new_heading = bool(new_section and new_title)
            if has_new_heading:
                current_section, current_title = new_section, new_title
            if not current_section or not current_title:
                raise ValueError(f"분야명 또는 사업명을 확인하지 못했습니다: PDF {pdf_page}쪽")

            tables = find_tables(page)
            for element_index, table in enumerate(tables, 1):
                content = table_text(page, table, tables)
                if not content:
                    continue
                documents.append(
                    Document(
                        page_content=content,
                        metadata=make_metadata(
                            pdf_path,
                            page_number,
                            pdf_page,
                            current_section,
                            current_title,
                            "table",
                            element_index,
                            table_field(page, table),
                        ),
                    )
                )

            body = outside_table_text(page, tables, has_new_heading)
            faq_at = body.find("자주 하는 질문")
            update_match = UPDATE_RE.search(body)
            cut_points = [point for point in (faq_at, update_match.start() if update_match else None) if point is not None]
            body_end = min(cut_points) if cut_points else len(body)
            main_text = body[:body_end]
            documents.extend(
                split_fields(main_text, page_number, pdf_page, current_section, current_title, pdf_path)
            )

            if faq_at >= 0:
                faq_end = update_match.start() if update_match and update_match.start() > faq_at else len(body)
                faq_text = body[faq_at:faq_end]
                documents.extend(
                    split_faq(faq_text, page_number, pdf_page, current_section, current_title, pdf_path)
                )
            if update_match:
                update_text = normalize_text(body[update_match.start() :])
                if update_text:
                    documents.append(
                        Document(
                            page_content=update_text,
                            metadata=make_metadata(
                                pdf_path,
                                page_number,
                                pdf_page,
                                current_section,
                                current_title,
                                "notice",
                                1,
                                "2026년 변경사항",
                            ),
                        )
                    )

    return documents


def save_jsonl(documents: list[Document], output_path: Path = OUTPUT_PATH) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as stream:
        for document in documents:
            record = {
                "page_content": document.page_content,
                "metadata": document.metadata,
            }
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    documents = parse_pdf()
    save_jsonl(documents)
    by_type: dict[str, int] = {}
    pages = set()
    for document in documents:
        by_type[document.metadata["element_type"]] = by_type.get(document.metadata["element_type"], 0) + 1
        pages.add(document.metadata["pdf_page"])
    print(f"파싱 쪽: {len(pages)} / 요소: {len(documents)}")
    print(f"유형별 개수: {json.dumps(by_type, ensure_ascii=False, sort_keys=True)}")
    print(f"저장: {OUTPUT_PATH}")
    for document in documents:
        if document.metadata["element_type"] == "table":
            print("표 예시:", json.dumps(document.model_dump(), ensure_ascii=False)[:1000])
            break


if __name__ == "__main__":
    main()



