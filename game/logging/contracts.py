from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class LogEvent:
    timestamp: str
    level: str
    source: str
    message: str

    @staticmethod
    def get_current_timestamp() -> str:
        return datetime.now(timezone.utc).isoformat()

    @classmethod
    def create(cls, level: str, source: str, message: str) -> "LogEvent":
        return cls(cls.get_current_timestamp(), level, source, message)


class LogFormatter(ABC):
    @abstractmethod
    def format(self, event: LogEvent) -> str:
        ...


class Logger(ABC):
    @abstractmethod
    def log(self, event: LogEvent) -> None:
        ...

    @abstractmethod
    def set_formatter(self, formatter: LogFormatter) -> None:
        ...
