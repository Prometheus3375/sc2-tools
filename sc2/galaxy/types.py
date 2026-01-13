__all__ = (
    'BUILTIN_TYPES',
    'BuiltinType',
    'VoidType',
    )

from dataclasses import dataclass

BUILTIN_TYPES: dict[str, BuiltinType] = {}
"""
A mapping between type literal and :class:`BuiltinType` instances.
"""


@dataclass(slots=True)
class BuiltinType:
    name: str

    # noinspection PyDataclass
    def __post_init__(self, /) -> None:
        existing = BUILTIN_TYPES.setdefault(self.name, self)
        if existing is not self:
            raise ValueError(
                f'{self.__class__.__name__} with name {self.name!r} '
                f'already defined as {existing!r}'
                )


VoidType = BuiltinType('void')
