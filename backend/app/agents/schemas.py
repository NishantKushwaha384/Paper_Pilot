from typing import Literal

from pydantic import BaseModel


class Analysis(BaseModel):
    summary: str
    research_problem: str
    objectives: list[str]
    contributions: list[str]
    claims: list[str]


class Methodology(BaseModel):
    approach: str
    models: list[str]
    datasets: list[str]
    metrics: list[str]
    procedure: str
    missing_information: list[str]


class Verdict(BaseModel):
    status: Literal["supported", "contradicted", "insufficient_evidence"]
    chunk_id: int | None = None
    quote: str = ""


class ReproItem(BaseModel):
    field: str
    status: Literal["found", "partial", "missing", "not_applicable", "manual_check"]
    chunk_id: int | None = None
    quote: str = ""


class Reproducibility(BaseModel):
    items: list[ReproItem]


class Observation(BaseModel):
    text: str
    kind: Literal["documented", "hypothesis"]
    chunk_id: int | None = None
    quote: str = ""


class Review(BaseModel):
    observations: list[Observation]
    future_directions: list[str]
