from game.base.building import Building
from game.attributes.armor import Armor
from game.attributes.health import Health
from game.events.observer import Observer
from game.events.unit_event import EventType, UnitEvent
from game.factories.unit_factory import UnitFactory
from game.field.game_field import GameField
from game.units.unit import Unit
from game.units.unit_kind import UnitKind


class Base(Observer):
    BUILD_COST = 30
    RESEARCH_COST = 20
    UNIT_COST = 10

    def __init__(
        self, field: GameField, max_units: int, health: int = 300,
        defense_level: int = 10, resources: int = 0, *, position: tuple[int, int] | None = None,
    ) -> None:
        if not isinstance(max_units, int) or not isinstance(resources, int):
            raise TypeError("Лимит и ресурсы должны быть целыми числами")
        if max_units <= 0 or resources < 0:
            raise ValueError("Лимит должен быть положительным, ресурсы — неотрицательными")
        self._field = field
        self._health = Health(health)
        self._defense = Armor(defense_level)
        self._max_units = max_units
        self._resources = resources
        self._reserves: dict[str, int] = {}
        self._research: set[str] = set()
        self._units: dict[str, Unit] = {}
        field._register_base(self, position)

    @property
    def health(self) -> Health:
        return self._health

    @property
    def defense_level(self) -> int:
        return self._defense.value

    @property
    def resources(self) -> int:
        return self._resources

    @property
    def max_units(self) -> int:
        return self._max_units

    def size(self) -> int:
        return len(self._units)

    def create_unit(self, factory: UnitFactory, kind: UnitKind, x: int, y: int) -> Unit:
        if self._field is None:
            raise ValueError("База снята с поля")
        if self.size() >= self._max_units:
            raise OverflowError("Достигнут лимит юнитов базы")
        unit, = self._field.populate(factory, kind, [(x, y)])
        self._units[unit.unit_id] = unit
        if "attack_upgrade" in self._research:
            unit.upgrade_attack()
        unit.set_owner(self)
        unit.subscribe(self)
        unit.notify(UnitEvent(EventType.CREATED, unit.unit_id))
        return unit

    @property
    def field(self) -> GameField:
        if self._field is None:
            raise ValueError("База снята с поля")
        return self._field

    @property
    def available(self) -> int:
        return self.resources - sum(self._reserves.values())

    @property
    def technologies(self) -> tuple[str, ...]:
        return tuple(sorted(self._research))

    def buildings(self) -> tuple[Building, ...]:
        return tuple(b for b in self.field.terrain_map.buildings() if b.building_id in self._reserves)

    def reserved(self, building_id: str) -> int:
        if building_id not in self._reserves:
            raise ValueError("У базы нет казармы с таким ID")
        return self._reserves[building_id]

    def _check_funds(self, amount: int) -> None:
        if type(amount) is not int or amount <= 0:
            raise ValueError("Сумма должна быть положительным целым числом")
        if amount > self.available:
            raise ValueError("Недостаточно свободных ресурсов")

    def build(self, kind: str, x: int, y: int) -> Building:
        if kind != "barracks":
            raise ValueError("Неизвестный тип здания")
        self._check_funds(self.BUILD_COST)
        building = Building(kind, x, y)
        self.field.place_building(building)
        self._reserves[building.building_id] = 0
        self._resources -= self.BUILD_COST
        return building

    def research(self, technology: str) -> None:
        if technology != "attack_upgrade" or technology in self._research:
            raise ValueError("Исследование неизвестно или уже завершено")
        if not self.buildings():
            raise ValueError("Для исследования нужна казарма")
        self._check_funds(self.RESEARCH_COST)
        for unit in self._units.values():
            unit.upgrade_attack()
        self._research.add(technology)
        self._resources -= self.RESEARCH_COST

    def reserve(self, building_id: str, amount: int) -> None:
        self.reserved(building_id)
        self._check_funds(amount)
        self._reserves[building_id] += amount

    def recruit(
        self, factory: UnitFactory, kind: UnitKind, x: int, y: int, *, building_id: str | None = None
    ) -> Unit:
        if building_id is None:
            self._check_funds(self.UNIT_COST)
        elif self.reserved(building_id) < self.UNIT_COST:
            raise ValueError("Недостаточно ресурсов в резерве казармы")
        unit = self.create_unit(factory, kind, x, y)
        if building_id is not None:
            self._reserves[building_id] -= self.UNIT_COST
        self._resources -= self.UNIT_COST
        return unit

    def remove_unit(self, unit_id: str) -> Unit:
        unit = self._units.pop(unit_id)
        unit.set_owner(None)
        unit.unsubscribe(self)
        return unit

    def receive_resources(self, unit: Unit, amount: int) -> None:
        if self._units.get(unit.unit_id) is not unit or not unit.is_alive():
            raise ValueError("Юнит не принадлежит базе или погиб")
        if type(amount) is not int or amount < 0:
            raise ValueError("Количество ресурсов должно быть неотрицательным целым числом")
        self._resources += amount

    def _detach(self) -> None:
        for unit_id in tuple(self._units):
            self.remove_unit(unit_id)
        self._reserves.clear()
        self._field = None

    def on_unit_event(self, event: UnitEvent) -> None:
        if event.type is EventType.DESTROYED and event.unit_id in self._units:
            self.remove_unit(event.unit_id)

    def __str__(self) -> str:
        return (
            f"База: HP {self.health.value}/{self.health.max_value}, защита {self.defense_level}, "
            f"войска {self.size()}/{self.max_units}, ресурсы {self.resources}"
        )
