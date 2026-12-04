from pathlib import Path

from game.logging.contracts import LogEvent, LogFormatter, Logger


class FormattedLogger(Logger):
    def __init__(self, formatter: LogFormatter) -> None:
        self._formatter = formatter

    def set_formatter(self, formatter: LogFormatter) -> None:
        self._formatter = formatter


class ConsoleLogger(FormattedLogger):
    def log(self, event: LogEvent) -> None:
        print(self._formatter.format(event))


class FileLogger(FormattedLogger):
    def __init__(self, path: str | Path, formatter: LogFormatter) -> None:
        super().__init__(formatter)
        self._path = Path(path)

    def log(self, event: LogEvent) -> None:
        line = self._formatter.format(event)
        with self._path.open("a", encoding="utf-8", newline="") as stream:
            stream.write(line + "\n")


class NullLogger(Logger):
    def log(self, event: LogEvent) -> None:
        pass

    def set_formatter(self, formatter: LogFormatter) -> None:
        pass
