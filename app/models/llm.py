"""Structured-output schemas sent to Claude (as JSON schema via `output_format`) and validated on return."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ------------------------------------------------------------------ answering (§E.5)
class TableCellRef(BaseModel):
    row: int
    col: int


class EvidenceItem(BaseModel):
    element_id: str = Field(description="ID of an element listed in the context, e.g. e_ab12_005_004")
    page: int
    evidence_type: Literal["text", "table_cell", "table_row", "chart_value", "figure_region", "diagram_relation", "ocr_text"]
    quote: str = Field(description="Exact text copied from the element; empty string for purely visual evidence")
    table_cell: TableCellRef | None = Field(description="Row/column index in the element's table grid, if a table cell")
    visual_detail: str | None = Field(description="What was read from the page image, e.g. 'third bar, labelled 12'")
    supports: str = Field(description="Which part of the answer this item supports")


class Operand(BaseModel):
    name: str = Field(description="Identifier used in the expression, e.g. a, b, q3")
    value: float
    unit: str | None
    evidence_index: int = Field(description="0-based index into the evidence list that states this value")


class Calculation(BaseModel):
    expression: str = Field(description="Arithmetic over operand names only, e.g. (a - b) / b * 100")
    operands: list[Operand]
    result_unit: str | None
    rounding: int | None = Field(description="Decimal places for the result")


class Ambiguity(BaseModel):
    is_ambiguous: bool
    interpretations: list[str]
    assumption: str | None
    clarifying_question: str | None


class ModelAnswer(BaseModel):
    answer: str | None = Field(description="Direct answer; null if insufficient or clarification is needed")
    evidence_status: Literal["sufficient", "partial", "insufficient"]
    confidence: float = Field(description="0.0 to 1.0")
    reasoning_summary: str = Field(description="At most two sentences: how the answer follows from the evidence")
    evidence: list[EvidenceItem]
    calculation: Calculation | None
    ambiguity: Ambiguity
    missing_information: str | None
    additional_pages_needed: list[int]


# ------------------------------------------------------------------ query analysis (§E.1)
class QueryAnalysis(BaseModel):
    question_types: list[Literal["text", "layout", "table", "chart", "diagram", "image", "numeric", "cross_page", "scanned", "other"]]
    sub_queries: list[str] = Field(description="Self-contained search queries, one per piece of information needed")
    needs_calculation: bool
    expected_answer_type: Literal["number", "text", "list", "boolean"]
    entities: list[str]
    periods: list[str]
    possibly_ambiguous: bool


# ------------------------------------------------------------------ page enrichment (§D.2 step 8)
class DataTable(BaseModel):
    columns: list[str]
    rows: list[list[str]]
    values_are: Literal["labelled", "estimated"]


class DiagramEdge(BaseModel):
    source: str
    target: str
    label: str | None


class DiagramGraph(BaseModel):
    nodes: list[str]
    edges: list[DiagramEdge]


class VisualElement(BaseModel):
    region_id: str | None = Field(description="ID of a listed candidate region, or null if newly found")
    box: list[float] | None = Field(description="Region in the image, in the coordinate convention stated in the "
                                                "instructions; only if region_id is null")
    kind: Literal["bar_chart", "line_chart", "pie_chart", "scatter", "area_chart", "table", "diagram", "photo", "logo", "other"]
    label: str | None = Field(description="Caption label such as 'Figure 2' or 'Table 1' if visible")
    title: str | None
    description: str
    axes: dict[str, str] | None = Field(description="e.g. {'x': 'Month', 'y': 'Units (000)'}")
    legend: list[str]
    data: DataTable | None = Field(description="Chart values as a table; for tables found only in the image, the table")
    diagram: DiagramGraph | None
    continues_previous_page: bool
    continues_next_page: bool


class PageEnrichment(BaseModel):
    page_summary: str
    page_type: Literal["text", "table", "chart", "diagram", "mixed", "cover", "toc", "scanned_text", "blank", "other"]
    reading_order_text: str | None = Field(description="Markdown transcription, only when asked (scanned or low-quality pages)")
    visual_elements: list[VisualElement]
