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
    source_document: str = Field(..., description="Act name, case citation, or article reference. MUST NOT BE THE PAGE NUMBERS OR DOCUMENT NAMES. MUST BE LABLEED BAESD ON THE LEGALE DOMAIN")
    domain: LegalDomain
    content: str = Field(..., description="Retrieved text content")
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    section_reference: Optional[str] = Field(
        default=None,
        description=" references must be based on chapters, sections and sendances.  MUST NOT BE THE PAGE NUMBERS OR DOCUMENT NAMES. e.g. 'Chapter 1 Section 303', 'Article 12(1)', 'Chapter IV'"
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