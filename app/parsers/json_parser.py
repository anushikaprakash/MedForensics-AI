import json

from .base import BaseParser, ParseResult
from .normalization import normalize_record


class JSONParser(BaseParser):
    name, version, extension = "Generic JSON Parser", "1.0", ".json"

    def parse(self, evidence, path):
        self.validate(path); result = ParseResult()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            result.errors.append(f"Malformed JSON: {error.msg if hasattr(error, 'msg') else 'invalid UTF-8'}")
            return result
        if isinstance(data, dict) and isinstance(data.get("events"), list): records = data["events"]
        elif isinstance(data, list): records = data
        elif isinstance(data, dict): records = [data]
        else:
            result.errors.append("JSON top level must be an object, event list, or object containing an events list.")
            return result
        for index, record in enumerate(records, start=1):
            result.total_records += 1
            if not isinstance(record, dict):
                result.skipped_records += 1; result.warnings.append(f"JSON record {index} is not an object and was skipped."); continue
            event, warnings = normalize_record(record, f"JSON record {index}", "JSON", evidence.source_system)
            result.events.append(event); result.warnings.extend(warnings); result.parsed_records += 1
        return result
