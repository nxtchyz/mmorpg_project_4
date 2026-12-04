from collections.abc import Iterable
from copy import deepcopy
from typing import TYPE_CHECKING

from game.logging.session import record
from game.base.building import Building
from game.factories.unit_factory import UnitFactory
from game.field.game_field_iterator import GameFieldIterator
from game.terrain.terrain_map import TerrainMap
from game.units.unit import Unit
from game.units.unit_kind import UnitKind


if TYPE_CHECKING:
    from game.base.base import Base


class GameField:
    def __init__(self, width: int, height: int, max_units: int) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Размеры поля должны быть положительными")
        if not 0 < max_units <= width * height:
            raise ValueError("Лимит юнитов должен быть от 1 до количества клеток поля")
        self._width = width
        self._height = height
        self._max_units = max_units
        self._bases: list[Base] = []
        self._terrain_map = TerrainMap(width, height)
        self._cells = self._empty_cells(width, height)
        self._count = 0

    @classmethod
    def from_moved(cls, other: "GameField") -> "GameField":
        field = cls(other.width, other.height, other.max_units)
        field.move_from(other)
        return field

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def max_units(self) -> int:
        return self._max_units

    @property
    def terrain_map(self) -> TerrainMap:
        return self._terrain_map

    def is_inside(self, x: int, y: int) -> bool:
        return 0 <= x < self._width and 0 <= y < self._height

    def _register_base(self, base: "Base", position: tuple[int, int] | None) -> None:
        if position is not None:
            x, y = position
            self._check_inside(x, y)
            if not self.is_free(x, y):
                raise ValueError("Клетка базы занята")
            self.terrain_map._mark_base(x, y)
        self._bases.append(base)

    def is_free(self, x: int, y: int) -> bool:
        return (
            self.is_inside(x, y) and self._cells[y][x] is None
            and not self.terrain_map.has_base(x, y) and self.terrain_map.building_at(x, y) is None
        )

    def place_building(self, building: Building) -> None:
        self._check_inside(building.x, building.y)
        if not self.is_free(building.x, building.y):
            raise ValueError("Клетка для постройки занята")
        self.terrain_map._place_building(building)

    def is_full(self) -> bool:
        return self._count >= self._max_units

    def add_unit(self, unit: Unit) -> None:
        x, y = unit.position
        self._check_inside(x, y)
        if not self.is_free(x, y):
            raise ValueError(f"Клетка ({x}, {y}) уже занята")
        if self.is_full():
            raise OverflowError(f"На поле уже максимум юнитов: {self._max_units}")
        if not self.terrain_map.get_terrain(x, y).can_enter(unit):
            raise ValueError("Юнит не может войти в эту клетку")
        if any(existing.unit_id == unit.unit_id for existing in self):
            raise ValueError("Юнит с таким ID уже есть на поле")
        self._cells[y][x] = unit
        self._count += 1

    def populate(
        self,
        factory: UnitFactory,
        kind: UnitKind,
        positions: Iterable[tuple[int, int]],
    ) -> list[Unit]:
        if not factory.supports(kind):
            raise ValueError(f"Фабрика {type(factory).__name__} не создаёт юнитов вида {kind.value}")
        positions = list(positions)
        if len(set(positions)) != len(positions):
            raise ValueError("Позиции для размещения повторяются")
        if self._count + len(positions) > self._max_units:
            raise OverflowError(f"Не хватит места: свободно {self._max_units - self._count}, нужно {len(positions)}")
        for x, y in positions:
            if not self.is_free(x, y):
                raise ValueError(f"Клетка ({x}, {y}) занята или за пределами поля")
        units = [factory.create_unit(kind, x, y) for x, y in positions]
        ids = {existing.unit_id for existing in self}
        for unit, position in zip(units, positions):
            if unit.position != position or unit.unit_id in ids:
                raise ValueError("Фабрика вернула неверную позицию или повторный ID")
            if not self.terrain_map.get_terrain(*position).can_enter(unit):
                raise ValueError("Юнит не может войти в эту клетку")
            ids.add(unit.unit_id)
        for unit in units:
            x, y = unit.position
            self._cells[y][x] = unit
        self._count += len(units)
        return units

    def remove_unit(self, x: int, y: int) -> Unit:
        unit = self.get_unit(x, y)
        if unit is None:
            raise KeyError(f"На клетке ({x}, {y}) нет юнита")
        unit.leave_base()
        self._cells[y][x] = None
        self._count -= 1
        return unit

    def get_unit(self, x: int, y: int) -> Unit | None:
        self._check_inside(x, y)
        return self._cells[y][x]

    def move_unit(self, from_x: int, from_y: int, to_x: int, to_y: int) -> None:
        unit = self.get_unit(from_x, from_y)
        if unit is None:
            raise KeyError(f"На клетке ({from_x}, {from_y}) нет юнита")
        self._check_inside(to_x, to_y)
        if not self.is_free(to_x, to_y):
            raise ValueError(f"Клетка ({to_x}, {to_y}) уже занята")
        terrain = self.terrain_map.get_terrain(to_x, to_y)
        if not terrain.can_enter(unit):
            raise ValueError("Юнит не может войти в эту клетку")
        if unit.distance_to(to_x, to_y) > terrain.movement_range(unit):
            raise ValueError("Клетка вне дальности хода по этому ландшафту")
        unit.move_to(to_x, to_y)
        self._cells[from_y][from_x] = None
        self._cells[to_y][to_x] = unit

    def interact(self, unit: Unit) -> int:
        if self.get_unit(*unit.position) is not unit:
            raise ValueError("Юнит отсутствует на поле")
        obj = self.terrain_map.get_neutral_object_at(*unit.position)
        if obj is None:
            raise ValueError("На клетке нет нейтрального объекта")
        effect = obj.interact(unit)
        record("ENV", f"{unit.unit_id} активировал {obj}, эффект {effect}")
        return effect

    def hit(self, attacker: Unit, target: Unit) -> int:
        for unit in (attacker, target):
            if self.get_unit(*unit.position) is not unit:
                raise ValueError("Участник боя отсутствует на поле")
        terrain = self.terrain_map.get_terrain(*target.position)
        return attacker.hit(target, defense_bonus=terrain.defense_bonus(target))

    def size(self) -> int:
        return self._count

    def empty(self) -> bool:
        return self._count == 0

    def clear(self) -> None:
        for unit in self:
            unit.leave_base()
        self._cells = self._empty_cells(self._width, self._height)
        self._count = 0

    def copy(self) -> "GameField":
        field = GameField(self._width, self._height, self._max_units)
        field._terrain_map = deepcopy(self._terrain_map)
        for unit in self:
            field._cells[unit.y][unit.x] = unit.clone()
            field._count += 1
        return field

    def assign(self, other: "GameField") -> None:
        if other is self:
            return
        self.move_from(other.copy())

    def move_from(self, other: "GameField") -> None:
        if other is self:
            return
        for base in self._bases:
            base._detach()
        self._bases, other._bases = other._bases, []
        for base in self._bases:
            base._field = self
        self._terrain_map = other._terrain_map
        other._terrain_map = TerrainMap(other.width, other.height)
        self._width = other._width
        self._height = other._height
        self._max_units = other._max_units
        self._cells = other._cells
        self._count = other._count
        other._cells = self._empty_cells(other._width, other._height)
        other._count = 0

    def _check_inside(self, x: int, y: int) -> None:
        if not self.is_inside(x, y):
            raise IndexError(f"Клетка ({x}, {y}) за пределами поля {self._width}x{self._height}")

    @staticmethod
    def _empty_cells(width: int, height: int) -> list[list[Unit | None]]:
        return [[None] * width for _ in range(height)]

    def __copy__(self) -> "GameField":
        return self.copy()

    def __deepcopy__(self, memo: dict) -> "GameField":
        field = self.copy()
        memo[id(self)] = field
        return field

    def __iter__(self) -> GameFieldIterator:
        return GameFieldIterator(self)

    def __len__(self) -> int:
        return self.size()

    def __str__(self) -> str:
        border = " ".join("X" * (self._width + 2))
        rows = [border]
        for y, row in enumerate(self._cells):
            cells = " ".join(
                unit.get_symbol() if unit else "B" if self.terrain_map.has_base(x, y)
                else "K" if self.terrain_map.building_at(x, y) else " "
                for x, unit in enumerate(row)
            )
            rows.append(f"X {cells} X")
        rows.append(border)
        return "\n".join(rows)
