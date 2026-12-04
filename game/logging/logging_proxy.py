from pathlib import Path

from game.logging.contracts import LogEvent, LogFormatter, Logger
from game.logging.formatters import TextFormatter, create_formatter
from game.logging.loggers import ConsoleLogger, FileLogger, NullLogger


class LoggingProxy(Logger):
    def __init__(self, logger: Logger | None = None, formatter: LogFormatter | None = None) -> None:
        self._formatter = formatter if formatter is not None else TextFormatter()
        self.set_logger(logger if logger is not None else NullLogger())

    def log(self, event: LogEvent) -> None:
        self._logger.log(event)

    def set_logger(self, logger: Logger) -> None:
        if isinstance(logger, LoggingProxy):
            raise ValueError("Получателем должен быть конечный логгер")
        logger.set_formatter(self._formatter)
        self._logger = logger

    def set_formatter(self, formatter: LogFormatter) -> None:
        self._logger.set_formatter(formatter)
        self._formatter = formatter

    def set_logger_from_string(self, name: str, path: str | Path | None = None) -> None:
        if path is not None and name != "file":
            raise ValueError("Путь задаётся только для файлового журнала")
        match name:
            case "console":
                self.set_logger(ConsoleLogger(self._formatter))
            case "file":
                if not path:
                    raise ValueError("Укажите путь к файлу журнала")
                self.set_logger(FileLogger(path, self._formatter))
            case "null":
                self.set_logger(NullLogger())
            case _:
                raise ValueError(f"Неизвестный получатель журнала: {name}")

    def set_formatter_from_string(self, name: str) -> None:
        self.set_formatter(create_formatter(name))
