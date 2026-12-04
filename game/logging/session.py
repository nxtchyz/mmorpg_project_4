from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from game.logging.contracts import Logger, LogEvent


class Journal:
    def __init__(self, logger: Logger) -> None:
        self.logger = logger
        self.error = ""


_current = ContextVar[Journal | None]("journal", default=None)


@contextmanager
def recording(logger: Logger) -> Iterator[Journal]:
    journal = Journal(logger)
    token = _current.set(journal)
    try:
        yield journal
    finally:
        _current.reset(token)


def record(source: str, message: str, level: str = "INFO") -> None:
    journal = _current.get()
    if journal is not None and not journal.error:
        try:
            journal.logger.log(LogEvent.create(level, source, message))
        except (OSError, UnicodeError) as error:
            journal.error = f"Ошибка записи журнала: {error}"
