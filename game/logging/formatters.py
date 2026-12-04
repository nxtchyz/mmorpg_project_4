import csv
import json
import re
from dataclasses import asdict
from io import StringIO

from game.logging.contracts import LogEvent, LogFormatter


class TextFormatter(LogFormatter):
    def format(self, event: LogEvent) -> str:
        return f"[{event.timestamp}] [{event.level}] [{event.source}] {event.message}"


class JsonFormatter(LogFormatter):
    def format(self, event: LogEvent) -> str:
        return json.dumps(asdict(event), ensure_ascii=False)


class CsvFormatter(LogFormatter):
    def format(self, event: LogEvent) -> str:
        fields = (event.timestamp, event.level, event.source, event.message)
        row = StringIO(newline="")
        writer = csv.writer(row, delimiter=";", lineterminator="\n")
        writer.writerow(re.sub(r"\r\n|[;\r\n]", " ", field) for field in fields)
        return row.getvalue().removesuffix("\n")


def create_formatter(name: str) -> LogFormatter:
    match name:
        case "text":
            return TextFormatter()
        case "json":
            return JsonFormatter()
        case "csv":
            return CsvFormatter()
        case _:
            raise ValueError(f"Неизвестный формат журнала: {name}")
