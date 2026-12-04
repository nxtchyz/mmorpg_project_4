from abc import ABC, abstractmethod

from game.units.unit import Unit


class NeutralObject(ABC):
    def interact(self, unit: Unit) -> int:
        if not unit.is_alive():
            raise ValueError("Погибший юнит не может взаимодействовать с объектом")
        return self._apply(unit)

    @abstractmethod
    def _apply(self, unit: Unit) -> int:
        ...

    def __str__(self) -> str:
        return type(self).__name__
