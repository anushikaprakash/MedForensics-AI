from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ParseResult:
    events: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    total_records: int = 0
    parsed_records: int = 0
    skipped_records: int = 0


class BaseParser:
    name = "base"
    version = "1.0"
    extension = ""

    def validate(self, path: Path) -> None:
        if path.suffix.lower() != self.extension:
            raise ValueError(f"{self.name} cannot parse {path.suffix} files.")
        if not path.is_file():
            raise FileNotFoundError("The stored evidence file is missing.")

    def parse(self, evidence, path: Path) -> ParseResult:
        raise NotImplementedError
