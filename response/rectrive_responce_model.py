from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
from .planner_responce_model import LegalDomain

class RetrievalStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    NOT_FOUND = "not_found"
    ERROR = "error"

class DocumentChunk(BaseModel):
    chunk_id: str
    source_document: str = Field(
        ...,
        description=(
            "Formal legal identifier for the source. MUST be the Act name, Constitutional Article, "
            "case citation, or ordinance title — e.g. 'Penal Code of Sri Lanka', "
            "'Constitution of Sri Lanka 1978', 'Kandyan Marriage and Divorce Act'. "
            "NEVER use page numbers, file names, or document paths."
        )
    )
    domain: LegalDomain
    content: str = Field(..., description="Retrieved text content")
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    section_reference: Optional[str] = Field(
        default=None,
        description=(
            "Precise legal locator within the source document. MUST use article numbers, section numbers, "
            "sub-section numbers, clause letters, or sentence numbers as they appear in the statute. "
            "Examples: 'Article 12(1)', 'Section 303', 'Section 303(2)(b)', 'Article 4 — Sentence 2', "
            "'Chapter IV, Section 17(a)', 'Clause 3 of Section 66'. "
            "NEVER use page numbers, page ranges, or generic document locations."
        )
    )
    retrieval_tool_used: str

class SubQuestionRetrieval(BaseModel):
    sub_question_id: str
    question: str
    retrieval_status: RetrievalStatus
    retrieved_chunks: List[DocumentChunk]
    tool_calls_made: List[str] = Field(..., description="List of tool call signatures used")
    fallback_used: bool = Field(
        default=False,
        description="True if a secondary tool was used after primary returned no results"
    )
    retrieval_notes: Optional[str] = None

class RetrievalOutput(BaseModel):
    plan_reference: str = Field(..., description="Echo of original_query from ExecutionPlan")
    total_sub_questions_processed: int
    retrieval_results: List[SubQuestionRetrieval]
    overall_retrieval_status: RetrievalStatus
    missing_domains: Optional[List[str]] = Field(
        default=None,
        description="Domains where retrieval returned no content"
    )
    retrieval_agent_notes: Optional[str] = None