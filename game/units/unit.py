from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from uuid import uuid4
from weakref import ReferenceType, ref

from game.logging.session import record
from game.attributes.armor import Armor
from game.attributes.attack import Attack
from game.attributes.health import Health


from game.events.observable import Observable
from game.events.unit_event import EventType, UnitEvent


if TYPE_CHECKING:
    from game.base.base import Base


class Unit(Observable, ABC):
    def __init__(
        self,
        health: Health,
        armor: Armor,
        attack: Attack,
        speed: int,
        attack_range: int,
        x: int = 0,
        y: int = 0,
    ) -> None:
        if speed <= 0:
            raise ValueError("Скорость юнита должна быть положительной")
        if attack_range <= 0:
            raise ValueError("Дальность атаки должна быть положительной")
        self._check_coordinates(x, y)
        self._unit_id = uuid4().hex
        super().__init__()
        self._health = health
        self._health._on_damage = self._on_damage
        self._armor = armor
        self._attack = attack
        self._owner: ReferenceType[Base] | None = None
        self.finish_action()
        self._speed = speed
        self._attack_range = attack_range
        self._x = x
        self._y = y

    @property
    def unit_id(self) -> str:
        return self._unit_id

    @property
    def health(self) -> Health:
        return self._health

    @property
    def armor(self) -> Armor:
        return Armor(self._armor.value + self._armor_bonus) if self._armor_bonus else self._armor

    @property
    def attack(self) -> Attack:
        return Attack(self._attack.value + self._attack_bonus) if self._attack_bonus else self._attack

    @property
    def speed(self) -> int:
        return self._speed + self._speed_bonus

    @property
    def attack_range(self) -> int:
        return self._attack_range

    @property
    def x(self) -> int:
        return self._x

    @property
    def y(self) -> int:
        return self._y

    @property
    def position(self) -> tuple[int, int]:
        return self._x, self._y

    def distance_to(self, x: int, y: int) -> int:
        return max(abs(self._x - x), abs(self._y - y))

    def can_reach(self, x: int, y: int) -> bool:
        return self.distance_to(x, y) <= self.speed

    def move_to(self, x: int, y: int) -> None:
        self._check_coordinates(x, y)
        if not self.is_alive():
            raise ValueError(f"{self.get_type()} погиб и не может перемещаться")
        if not self.can_reach(x, y):
            raise ValueError(f"{self.get_type()} не может пройти больше {self.speed} клеток за ход")
        self._x = x
        self._y = y
        self.finish_action()
        record("UNIT", f"{self.unit_id} переместился на {self.position}")

    def set_owner(self, base: "Base | None") -> None:
        self._owner = ref(base) if base is not None else None

    def leave_base(self) -> None:
        owner = self._owner() if self._owner else None
        if owner is not None:
            owner.remove_unit(self.unit_id)

    def __getstate__(self) -> dict:
        return {**self.__dict__, "_owner": None}

    def collect(self, amount: int) -> None:
        owner = self._owner() if self._owner else None
        if owner is None:
            raise ValueError("Для сбора ресурсов нужна база")
        owner.receive_resources(self, amount)
        record("UNIT", f"{self.unit_id} собрал ресурсов: {amount}")

    def empower(self, *, armor: int = 0, attack: int = 0, speed: int = 0) -> None:
        if any(type(value) is not int or value < 0 for value in (armor, attack, speed)):
            raise ValueError("Бонусы должны быть неотрицательными целыми числами")
        self._armor_bonus = armor
        self._attack_bonus = attack
        self._speed_bonus = speed

    def upgrade_attack(self) -> None:
        self._attack = Attack(self._attack.value + 2)

    def finish_action(self) -> None:
        self._armor_bonus = self._attack_bonus = self._speed_bonus = 0

    def is_alive(self) -> bool:
        return not self._health.is_zero()

    def take_damage(self, damage: int) -> int:
        if damage < 0:
            raise ValueError("Урон не может быть отрицательным")
        return self._health.decrease(damage)

    def _on_damage(self, lost: int) -> None:
        destroyed = self._health.is_zero()
        record("COMBAT", f"{self.unit_id} потерял {lost} HP, осталось {self.health.value}")
        self.notify(UnitEvent(EventType.DAMAGED, self.unit_id, lost))
        if destroyed:
            record("COMBAT", f"{self.unit_id} погиб", "ALERT")
            self.notify(UnitEvent(EventType.DESTROYED, self.unit_id, lost))

    def hit(self, target: "Unit", *, defense_bonus: int = 0) -> int:
        if target is self:
            raise ValueError("Юнит не может атаковать сам себя")
        if not self.is_alive():
            raise ValueError(f"{self.get_type()} погиб и не может атаковать")
        if not target.is_alive():
            raise ValueError(f"{target.get_type()} уже погиб")
        if self.distance_to(target.x, target.y) > self._attack_range:
            raise ValueError(f"{target.get_type()} вне дальности атаки")
        damage = self.attack.calculate_damage(Armor(target.armor.value + defense_bonus))
        lost = target.take_damage(damage)
        record("UNIT", f"{self.unit_id} атаковал {target.unit_id}, урон {lost}")
        self.finish_action()
        return lost

    @staticmethod
    def _check_coordinates(x: int, y: int) -> None:
        if x < 0 or y < 0:
            raise ValueError("Координаты юнита не могут быть отрицательными")

    @abstractmethod
    def get_category(self) -> str:
        ...

    @abstractmethod
    def get_type(self) -> str:
        ...

    @abstractmethod
    def get_symbol(self) -> str:
        ...

    @abstractmethod
    def clone(self) -> "Unit":
        ...

    def __str__(self) -> str:
        return (
            f"{self.get_type()} [{self.get_symbol()}] ({self._x}, {self._y}) "
            f"HP {self._health.value}/{self._health.max_value} "
            f"ARM {self.armor.value} ATK {self.attack.value}"
        )
