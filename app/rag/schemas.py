from dataclasses import dataclass, field


@dataclass
class Source:
    document_name: str
    page_number: int


@dataclass
class RAGResponse:
    answer: str
    sources: list[Source]
    reasoning: str = ""
    suggestions: list[str] = field(default_factory=list)
