__all__ = (
    'Type',
    'ExpressionType',
    'TypeAnyType',
    'BUILTIN_TYPES',
    'BuiltinType',
    'UnknownType',
    'TypeStructIdentifier',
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
    )

from abc import ABCMeta, abstractmethod
from typing import Any, Final, final


class Type(metaclass=ABCMeta):
    """
    Base class for classes representing types.
    """
    __slots__ = ()

    @property
    @abstractmethod
    def identifier(self, /) -> str:
        """
        String representation of this type.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def dimensions(self, /) -> int:
        """
        Number of dimensions of this type.
        Zero means the type is scalar.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def as_expression_type(self, /) -> ExpressionType:
        """
        Converts this type to a type that can represent results of expressions.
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

    #     cls.__dict__.pop('__setattr__', None)
    #     cls.__dict__.pop('__delattr__', None)
    #
    # def __setattr__(self, key: str, value: Any, /) -> None:
    #     raise AttributeError(f'cannot set attributes for instances of {self.__class__}')
    #
    # def __delattr__(self, key: str, /) -> None:
    #     raise AttributeError(f'cannot delete attributes from instances of {self.__class__}')

    def __repr__(self, /) -> str:
        attrs = ', '.join(f'attr={getattr(self, attr)!r}' for attr in self.__slots__)
        return f'<{self.__class__.__name__} {attrs}>'


class ExpressionType(Type, metaclass=ABCMeta):
    """
    Base class for types that can represent results of expressions.
    """
    __slots__ = ()

    @property
    @final
    def as_expression_type(self, /) -> ExpressionType:
        return self


@final
class TypeAnyType(ExpressionType):
    """
    A class for ``TypeAny``.
    """
    __slots__ = ()

    def __init__(self, /, *args, **kwargs) -> None:
        raise TypeError(f'cannot instantiate type {TypeAnyType.__name__!r}')

    identifier: Final[str] = '<any>'
    dimensions: Final[int] = 0
    is_declarable: Final[bool] = False
    is_assignable: Final[bool] = True
    is_nullable: Final[bool] = True
    is_returnable: Final[bool] = True

    def __repr__(self, /) -> str:
        return 'TypeAny'


TypeAny = object.__new__(TypeAnyType)
"""
Special type to denote that actual type is unknown during compile time.
"""


@final
class SpecialType(Type):
    """
    Special types.
    """
    __slots__ = 'identifier',

    # Annotation required to indicate that abstract property is implemented.
    identifier: str

    def __init__(self, name: str, /) -> None:
        self.identifier = name

    dimensions: Final[int] = 0
    as_expression_type: Final[ExpressionType] = TypeAny
    is_declarable: Final[bool] = False
    is_assignable: Final[bool] = False
    is_nullable: Final[bool] = False
    is_returnable: Final[bool] = False


TypeNull = SpecialType('<null>')
"""
Special type that is used by literal 'null'.
"""

TypeStructIdentifier = SpecialType('<struct>')
"""
Special type that is used by struct identifiers.
"""

BUILTIN_TYPES: dict[str, BuiltinType] = {}
"""
A mapping between type names and :class:`BuiltinType` instances.
"""


@final
class BuiltinType(ExpressionType):
    """
    Any type that is built into Galaxy script.
    """
    __slots__ = 'identifier',

    identifier: str

    def __init__(self, name: str, /) -> None:
        self.identifier = name
        existing = BUILTIN_TYPES.setdefault(name, self)
        if existing is not self:
            raise ValueError(f'{BuiltinType.__name__} named as {name!r} is already defined')

    dimensions: Final[int] = 0

    @property
    def is_declarable(self, /) -> bool:
        return self is not TypeVoid

    @property
    def is_assignable(self, /) -> bool:
        return self is not TypeVoid

    @property
    def is_nullable(self, /) -> bool:
        return self not in _TypesNotNullable

    is_returnable: Final[bool] = True


@final
class UnknownType(Type):
    """
    Any undefined type.
    """
    __slots__ = 'name',

    def __init__(self, name: str, /) -> None:
        self.name = name

    @property
    def identifier(self, /) -> str:
        return f'<{self.name}>'

    dimensions: Final[int] = 0
    as_expression_type: Final[Type] = TypeAny
    is_declarable: Final[bool] = True
    is_assignable: Final[bool] = True
    is_nullable: Final[bool] = True
    is_returnable: Final[bool] = True

    def __eq__(self, other: Any, /) -> bool:
        return self.name == other.name if isinstance(other, UnknownType) else NotImplemented

    def __hash__(self, /) -> int:
        return hash(self.name)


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

TypeVoid = BuiltinType('void')
TypeBool = BuiltinType('bool')
TypeByte = BuiltinType('byte')
TypeInt = BuiltinType('int')
TypeFixed = BuiltinType('fixed')

TypesNumeric = frozenset((TypeByte, TypeInt, TypeFixed))
"""
Set of all builtin numeric types.
"""

_TypesNotNullable = frozenset((TypeVoid, TypeBool, TypeByte, TypeInt, TypeFixed))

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
def __init__(self, /, *args, **kwargs) -> None:
    raise TypeError(f'cannot instantiate type {self.__class__.__name__!r}')


SpecialType.__init__ = __init__
BuiltinType.__init__ = __init__
del __init__
