from game.logging.session import record
from game.base.base import Base
from game.base.building import Building
from game.factories.archer_factory import ArcherFactory
from game.factories.cavalry_factory import CavalryFactory
from game.factories.infantry_factory import InfantryFactory
from game.factories.unit_factory import UnitFactory
from game.objects.energy_source import EnergySource
from game.objects.neutral_object import NeutralObject
from game.objects.treasure_chest import TreasureChest
from game.units.unit import Unit
from game.units.unit_kind import UnitKind


class GameMediator:
    def __init__(self, base: Base) -> None:
        self.base = base
        self._factories = (InfantryFactory(), ArcherFactory(), CavalryFactory())

    def _factory(self, kind: UnitKind) -> UnitFactory:
        for factory in self._factories:
            if factory.supports(kind):
                return factory
        raise ValueError("Неизвестный вид юнита")

    def _unit(self, unit_id: str) -> Unit:
        for unit in self.base.field:
            if unit.unit_id == unit_id:
                return unit
        raise ValueError("Юнит с таким ID отсутствует на поле")

    def create_unit(self, kind: UnitKind, x: int, y: int) -> Unit:
        unit = self.base.recruit(self._factory(kind), kind, x, y)
        record("BASE", f"{self.base} создала {unit}, ID {unit.unit_id}")
        return unit

    def move_unit(self, unit_id: str, x: int, y: int) -> None:
        unit = self._unit(unit_id)
        self.base.field.move_unit(*unit.position, x, y)

    def attack(self, unit_id: str, target_id: str) -> int:
        return self.base.field.hit(self._unit(unit_id), self._unit(target_id))

    def _interact(self, unit_id: str, expected: type[NeutralObject], message: str) -> int:
        unit = self._unit(unit_id)
        field = self.base.field
        if not isinstance(field.terrain_map.get_neutral_object_at(*unit.position), expected):
            raise ValueError(message)
        return field.interact(unit)

    def collect_resource(self, unit_id: str) -> int:
        return self._interact(unit_id, TreasureChest, "На клетке нет сундука")

    def interact(self, unit_id: str) -> int:
        return self.base.field.interact(self._unit(unit_id))

    def heal(self, unit_id: str) -> int:
        return self._interact(unit_id, EnergySource, "На клетке нет источника")

    def build_building(self, kind: str, x: int, y: int) -> Building:
        building = self.base.build(kind, x, y)
        record("BASE", f"{self.base} построила {kind} на ({x}, {y})")
        return building

    def research(self, technology: str) -> None:
        self.base.research(technology)
        record("BASE", f"{self.base} завершила исследование {technology}")

    def distribute_resources(self, amount: int, building_id: str) -> None:
        self.base.reserve(building_id, amount)
        record("BASE", f"Казарме {building_id} выделено {amount}")

    def produce_unit(self, kind: UnitKind, building_id: str, x: int, y: int) -> Unit:
        unit = self.base.recruit(self._factory(kind), kind, x, y, building_id=building_id)
        record("BASE", f"{self.base} произвела {unit}, ID {unit.unit_id}")
        return unit
