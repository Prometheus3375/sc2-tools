__all__ = (
    'Type',
    'BUILTIN_TYPES',
    'BuiltinType',
    'UnknownType',
    'TypeStruct',
    'TypeVoid',
    'TypeNull',
    'TypeAny',
    'TypeAbilCmd',
    'TypeActor',
    'TypeActorScope',
    'TypeAIFilter',
    'TypeBank',
    'TypeBitmask',
    'TypeBool',
    'TypeByte',
    'TypeCameraInfo',
    'TypeColor',
    'TypeDatetime',
    'TypeDoodad',
    'TypeEffectHistory',
    'TypeFixed',
    'TypeGenericHandle',
    'TypeInt',
    'TypeMarker',
    'TypeOrder',
    'TypePlayerGroup',
    'TypePoint',
    'TypeRegion',
    'TypeRevealer',
    'TypeSound',
    'TypeSoundLink',
    'TypeString',
    'TypeText',
    'TypeTimer',
    'TypeTransmissionSource',
    'TypeTrigger',
    'TypeUnit',
    'TypeUnitFilter',
    'TypeUnitGroup',
    'TypeUnitRef',
    'TypeWave',
    'TypeWaveInfo',
    'TypeWaveTarget',
    'BOUNDS_BYTE',
    'BOUNDS_INT',
    'FIXED_MIN',
    'FIXED_MAX',
    'TypesNumeric',
    'TypesNotNullable',
    )

from abc import ABCMeta, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar, final


class Type(metaclass=ABCMeta):
    """
    Base class for classes representing types.
    """
    __slots__ = ()

    @property
    @abstractmethod
    def type_name(self, /) -> str:
        """
        Name of this type.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_declarable(self, /) -> bool:
        """
        Whether this type can be used in variable declarations.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_assignable(self, /) -> bool:
        """
        Whether variables of this type can be assigned.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_nullable(self, /) -> bool:
        """
        Whether literal ``null`` can be assigned to variables of this type.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_returnable(self, /) -> bool:
        """
        Whether this type can be used as a return type.
        """
        raise NotImplementedError

    def __init_subclass__(cls, /) -> None:
        hash_func = getattr(cls, '__hash__')
        if hash_func is None:
            raise TypeError(f'subclasses of {Type} must be hashable')

        if not callable(hash_func):
            raise TypeError(f'dunder method __hash__ of {cls} is not callable')


@final
@dataclass(frozen=True, slots=True)
class UnknownType(Type):
    """
    Any undefined type.
    """
    type_name: str = field()

    is_declarable: ClassVar[bool] = True
    is_assignable: ClassVar[bool] = True
    is_nullable: ClassVar[bool] = True
    is_returnable: ClassVar[bool] = True


@final
@dataclass(frozen=True, slots=True)
class SpecialType(Type):
    """
    Special types.
    """
    type_name: str = field()

    is_declarable: ClassVar[bool] = False

    @property
    def is_assignable(self, /) -> bool:
        return self is TypeAny

    is_nullable: ClassVar[bool] = True

    @property
    def is_returnable(self, /) -> bool:
        return self is TypeAny or self is TypeVoid


TypeAny = SpecialType('any')
"""
Special type to denote that actual type is unknown during compile time.
"""

TypeNull = SpecialType('null')
"""
Special type that is used by literal 'null'.
"""

TypeStruct = SpecialType('struct')
"""
Special type that is used by struct identifiers.
"""

TypeVoid = SpecialType('void')

BUILTIN_TYPES: dict[str, Type] = {TypeVoid.type_name: TypeVoid}
"""
A mapping between type names and :class:`BuiltinType` instances.
"""


@final
@dataclass(frozen=True, slots=True)
class BuiltinType(Type):
    """
    Any type that is built into Galaxy script.
    """
    type_name: str = field()

    is_declarable: ClassVar[bool] = True
    is_assignable: ClassVar[bool] = True

    @property
    def is_nullable(self, /) -> bool:
        return self not in TypesNotNullable

    is_returnable: ClassVar[bool] = True

    def __init__(self, type_name: str, /) -> None:
        object.__setattr__(self, 'type_name', type_name)

        existing = BUILTIN_TYPES.setdefault(self.type_name, self)
        if existing is not self:
            raise ValueError(f'{BuiltinType.__name__}({type_name!r}) is already defined')

    def __repr__(self, /) -> str:
        return f'{BuiltinType.__name__}({self.type_name!r})'


# https://sc2mapster.fandom.com/wiki/Types/Byte
BOUNDS_BYTE = range(-127, 127 + 1)
"""
Range of values of type ``TypeByte``.
"""

# https://sc2mapster.fandom.com/wiki/Types/Int
BOUNDS_INT = range(-2_147_483_647, 2_147_483_647 + 1)
"""
Range of values of type ``TypeInt``.
"""

# https://sc2mapster.fandom.com/wiki/Types/Fixed
FIXED_MAX = (2 ** 31 - 1) / (2 ** 12)
"""
Maximum possible value of type ``TypeFixed``.
"""

FIXED_MIN = -FIXED_MAX
"""
Minimum possible value of type ``TypeFixed``.
"""

# todo add sizes of every variable in bits to check local size limit
#  the limit is 32767 bytes (almost 32 kilobytes)

TypeBool = BuiltinType('bool')
TypeByte = BuiltinType('byte')
TypeInt = BuiltinType('int')
TypeFixed = BuiltinType('fixed')

TypesNumeric = frozenset((TypeByte, TypeInt, TypeFixed))
"""
Set of all numeric types.
"""

TypesNotNullable = frozenset((TypeBool, TypeByte, TypeInt, TypeFixed))
"""
Set of all types that are not nullable.
"""

TypePoint = BuiltinType('point')

TypeString = BuiltinType('string')
TypeText = BuiltinType('text')

TypeAbilCmd = BuiltinType('abilcmd')
TypeActor = BuiltinType('actor')
TypeActorScope = BuiltinType('actorscope')
TypeAIFilter = BuiltinType('aifilter')
TypeBank = BuiltinType('bank')
TypeBitmask = BuiltinType('bitmask')
TypeCameraInfo = BuiltinType('camerainfo')
TypeColor = BuiltinType('color')
TypeDatetime = BuiltinType('datetime')
TypeDoodad = BuiltinType('doodad')
TypeEffectHistory = BuiltinType('effecthistory')
TypeGenericHandle = BuiltinType('generichandle')
TypeMarker = BuiltinType('marker')
TypeOrder = BuiltinType('order')
TypePlayerGroup = BuiltinType('playergroup')
TypeRegion = BuiltinType('region')
TypeRevealer = BuiltinType('revealer')
TypeSound = BuiltinType('sound')
TypeSoundLink = BuiltinType('soundlink')
TypeTimer = BuiltinType('timer')
TypeTransmissionSource = BuiltinType('transmissionsource')
TypeTrigger = BuiltinType('trigger')
TypeUnit = BuiltinType('unit')
TypeUnitFilter = BuiltinType('unitfilter')
TypeUnitGroup = BuiltinType('unitgroup')
TypeUnitRef = BuiltinType('unitref')
TypeWave = BuiltinType('wave')
TypeWaveInfo = BuiltinType('waveinfo')
TypeWaveTarget = BuiltinType('wavetarget')


# noinspection PyUnusedLocal
def __init__(self, type_name: str, /) -> None:
    raise TypeError(f'cannot instantiate type {self.__class__.__name__!r}')


SpecialType.__init__ = __init__
BuiltinType.__init__ = __init__
del __init__
