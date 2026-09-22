from .base import BaseParser, ParseResult
from .normalization import normalize_record, text_record


class TextParser(BaseParser):
    name, version, extension = "Generic Text Parser", "1.0", ".txt"

    def parse(self, evidence, path):
        self.validate(path); result = ParseResult()
        for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
            line = line.strip()
            if not line: continue
            result.total_records += 1
            event, warnings = normalize_record(text_record(line), f"TXT line {line_number}", "TXT", evidence.source_system)
            if event["event_timestamp"] is None: warnings.append(f"TXT line {line_number} has description only or no usable timestamp.")
            result.events.append(event); result.warnings.extend(warnings); result.parsed_records += 1
        return result
