from .csv_parser import CSVParser
from .json_parser import JSONParser
from .log_parser import LogParser
from .text_parser import TextParser


PARSERS = {".csv": CSVParser, ".json": JSONParser, ".txt": TextParser, ".log": LogParser}


def parser_for(extension):
    parser_class = PARSERS.get(extension.lower())
    if not parser_class:
        raise ValueError(f"No parser is available for {extension} evidence.")
    return parser_class()
