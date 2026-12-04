from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LogEvent:
    timestamp: str
    level: str
    source: str
    message: str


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
