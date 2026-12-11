import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Entry(BaseModel):
    id: str = Field(pattern=r"^KB-[0-9]{3}$")
    topic: Text
    source: Literal["assignment", "fictional Daily Brew example"]
    text: Text


def load_knowledge(path: Path) -> str:
    entries = TypeAdapter(list[Entry]).validate_json(path.read_bytes())
    if not entries or len({entry.id for entry in entries}) != len(entries):
        raise ValueError("Knowledge base requires entries with unique IDs")
    return "\n".join(
        json.dumps(entry.model_dump(), ensure_ascii=False) for entry in entries
    )
