from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from enum import Enum

class LegalDomain(str, Enum):
    CONSTITUTION = "constitution"
    CIVIL_LAW = "civil_law"
    CRIMINAL_LAW = "criminal_law"
    ENGLISH_LAW = "english_law"
    ROMAN_DUTCH_LAW = "roman_dutch_law"
    KANDYAN_LAW = "kandyan_law"
    THESAWALAMAI_LAW = "thesawalamai_law"
    MUSLIM_LAW = "muslim_law"
    PENAL_CODE = "penal_code"

class QueryIntent(str, Enum):
    DEFINITION = "definition"
    CASE_ANALYSIS = "case_analysis"
    PROCEDURAL = "procedural"
    RIGHTS_INQUIRY = "rights_inquiry"
    COMPARATIVE = "comparative"
    APPLICABILITY_CHECK = "applicability_check"

class SubQuestion(BaseModel):
    sub_question_id: str = Field(..., description="Unique ID e.g. sq_1, sq_2")
    question: str = Field(..., description="The atomic sub-question to be answered")
    domains: List[LegalDomain] = Field(..., description="Relevant legal domain(s) for retrieval")
    intent: QueryIntent
    depends_on: Optional[List[str]] = Field(
        default=None,
        description="IDs of sub-questions this depends on"
    )
    priority: int = Field(..., ge=1, description="Execution priority; 1 = highest")
    ambiguous: bool = Field(default=False, description="True if domain is uncertain")
    ambiguity_note: Optional[str] = Field(
        default=None,
        description="Explanation if ambiguous is True"
    )

class ExecutionPlan(BaseModel):
    original_query: str
    is_complex: bool
    total_sub_questions: int
    sub_questions: List[SubQuestion]
    execution_strategy: Literal["sequential", "parallel", "mixed"] = Field(
        ...,
        description="sequential if all depend on each other, parallel if independent, mixed otherwise"
    )
    planner_notes: Optional[str] = Field(
        default=None,
        description="Any important context the retrieval agent should know"
    )