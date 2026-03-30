from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class SymptomExtraction(BaseModel):  # <--- Make sure this name is exact
    symptom_name: str = Field(description="Match with the 29 standard symptoms")
    severity: int = Field(description="Scale 1-10", ge=1, le=10)
    is_regional: bool = Field(description="True if Singlish/Manglish used")
    mood_tags: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.now)
    raw_summary: str = Field(description="Brief summary")

# Schema for manual form updates
class ManualSymptomUpdate(BaseModel):
    symptom_name: Optional[str] = None
    severity: Optional[int] = None
    mood_tags: Optional[List[str]] = None
    raw_summary: Optional[str] = None