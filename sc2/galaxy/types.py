__all__ = (
    'Type',
    'BUILTIN_TYPES',
    'BuiltinType',
    'UnknownType',
    'TypeVoid',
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
    )

from abc import ABCMeta, abstractmethod
from dataclasses import dataclass, field
from typing import final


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

    is_declarable = True
    """
    Whether this type can be used in variable declarations.
    """

    is_assignable = True
    """
    Whether variables of this type can be assigned.
    """

    is_returnable = True
    """
    Whether this type can be returned from function calls.
    """


BUILTIN_TYPES: dict[str, Type] = {}
"""
A mapping between type literal and :class:`BuiltinType` instances.
"""


@final
class TypeVoidType(Type):
    """
    Class for void type.
    """
    type_name = 'void'
    is_declarable = False
    is_assignable = False
    is_returnable = True

    __slots__ = ()

    def __init__(self, /) -> None:
        raise TypeError(f'cannot instantiate type {TypeVoidType.__name__!r}')

    def __repr__(self, /) -> str:
        return 'TypeVoid'


TypeVoid = object.__new__(TypeVoidType)
BUILTIN_TYPES[TypeVoid.type_name] = TypeVoid


@dataclass(slots=True)
class BuiltinType(Type):
    """
    Any type that is built into Galaxy script.
    """
    type_name: str = field()

    # noinspection PyDataclass
    def __post_init__(self, /) -> None:
        existing = BUILTIN_TYPES.setdefault(self.name, self)
        if existing is not self:
            raise ValueError(
                f'{self.__class__.__name__} with name {self.type_name!r} '
                f'already defined as {existing!r}'
                )


@dataclass(slots=True)
class UnknownType(Type):
    """
    Any undefined type.
    """
    type_name: str = field()


TypeAbilCmd = BuiltinType('abilcmd')
TypeActor = BuiltinType('actor')
TypeActorScope = BuiltinType('actorscope')
TypeAIFilter = BuiltinType('aifilter')
TypeBank = BuiltinType('bank')
TypeBitmask = BuiltinType('bitmask')
TypeBool = BuiltinType('bool')
TypeByte = BuiltinType('byte')
TypeCameraInfo = BuiltinType('camerainfo')
TypeColor = BuiltinType('color')
TypeDatetime = BuiltinType('datetime')
TypeDoodad = BuiltinType('doodad')
TypeEffectHistory = BuiltinType('effecthistory')
TypeFixed = BuiltinType('fixed')
TypeGenericHandle = BuiltinType('generichandle')
TypeInt = BuiltinType('int')
TypeMarker = BuiltinType('marker')
TypeOrder = BuiltinType('order')
TypePlayerGroup = BuiltinType('playergroup')
TypePoint = BuiltinType('point')
TypeRegion = BuiltinType('region')
TypeRevealer = BuiltinType('revealer')
TypeSound = BuiltinType('sound')
TypeSoundLink = BuiltinType('soundlink')
TypeString = BuiltinType('string')
TypeText = BuiltinType('text')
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
