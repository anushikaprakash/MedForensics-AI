import csv

from .base import BaseParser, ParseResult
from .normalization import normalize_record


class CSVParser(BaseParser):
    name, version, extension = "Generic CSV Parser", "1.0", ".csv"

    def parse(self, evidence, path):
        self.validate(path)
        result = ParseResult()
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                result.errors.append("CSV header row is missing.")
                return result
            for row_number, row in enumerate(reader, start=2):
                if not any(str(v or "").strip() for v in row.values()):
                    continue
                result.total_records += 1
                if None in row:
                    result.skipped_records += 1
                    result.warnings.append(f"Row {row_number} has more values than headers and was skipped.")
                    continue
                event, warnings = normalize_record(row, f"CSV row {row_number}", "CSV", evidence.source_system)
                result.events.append(event); result.warnings.extend(warnings); result.parsed_records += 1
        return result
