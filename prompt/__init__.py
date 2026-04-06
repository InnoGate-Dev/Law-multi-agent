from .civil_law_prompt import CIVIL_LAW_PROMPT
from .constitution_prompt import CONSTITUTION_SYSTEM_PROMPT
from .criminal_law_prompt import CRIMINAL_LAW_SYSTEM_PROMPT
from .english_law_prompt import ENGLISH_LAW_SYSTEM_PROMPT
from .personal_law.kandyan_law_prompt import KANDYAN_LAW_PROMPT
from .personal_law.muslim_law_prompt import MUSLIM_LAW_PROMPT
from .personal_law.thesawalamai_law_prompt import THESAWALAMAI_PROMPT
from .roman_dutch_law_prompt import ROMAN_DUTCH_SYSTEM_PROMPT
from .supervisor_prompt import SUPERVISOR_PROMPT
from .penal_code_prompt import PENAL_CODE_SYSTEM_PROMPT

__all__ = [
    "CONSTITUTION_SYSTEM_PROMPT",
    "THESAWALAMAI_PROMPT",
    "KANDYAN_LAW_PROMPT",
    "MUSLIM_LAW_PROMPT",
    "ENGLISH_LAW_SYSTEM_PROMPT",
    "CRIMINAL_LAW_SYSTEM_PROMPT",
    "ROMAN_DUTCH_SYSTEM_PROMPT",
    "CIVIL_LAW_PROMPT",
    "SUPERVISOR_PROMPT",
    "PENAL_CODE_SYSTEM_PROMPT",
]
