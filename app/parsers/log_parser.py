from .base import ParseResult
from .normalization import normalize_record, text_record
from .text_parser import TextParser


class LogParser(TextParser):
    name, version, extension = "Generic Synthetic Log Parser", "1.0", ".log"

    def parse(self, evidence, path):
        self.validate(path); result = ParseResult()
        for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
            line = line.strip()
            if not line: continue
            result.total_records += 1
            record = text_record(line)
            if "|" in line:
                parts = [part.strip() for part in line.split("|")]
                if parts: record.setdefault("timestamp", parts[0])
                if len(parts) > 1: record.setdefault("severity", parts[1])
                if len(parts) > 2: record.setdefault("source_system", parts[2])
                if len(parts) > 3: record["description"] = " | ".join(parts[3:])
            event, warnings = normalize_record(record, f"LOG line {line_number}", "LOG", evidence.source_system)
            result.events.append(event); result.warnings.extend(warnings); result.parsed_records += 1
        return result
