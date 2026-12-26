"""Pydantic response models used by the extraction pipeline."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExtractedField(BaseModel):
    """A field value and the evidence supporting it in the source document."""

    model_config = ConfigDict(extra="ignore")

    value: Optional[str]
    is_present: bool
    confidence: Literal["high", "medium", "low"]
    page_number: Optional[int] = Field(ge=1)
    source_quote: Optional[str]


class ContractExtraction(BaseModel):
    """Structured extraction of key commercial contract terms."""

    model_config = ConfigDict(extra="ignore")

    parties: ExtractedField
    effective_date: ExtractedField
    term: ExtractedField
    termination_for_convenience: ExtractedField
    governing_law: ExtractedField
