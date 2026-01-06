__all__ = 'StringField', 'StringsMapping'

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Self

from common.types import AnyPath


@dataclass(slots=True)
class StringField:
    """
    A class representing a single string field.
    """
    value: str
    comment: str


class StringsMapping(dict[str, Self | StringField]):
    """
    A mapping representing string files of StarCraft 2.
    """
    __slots__ = ()

    def iterate_over_all_fields(self, key_prefix: str = '', /) -> Iterator[tuple[str, StringField]]:
        """
        Returns an iterator over all keys with fields inside this mapping
        including fields in nested mappings.
        :param key_prefix: A string prefix concatenated to all yielded keys.
        """
        for key, value in self.items():
            if isinstance(value, StringField):
                yield f'{key_prefix}{key}', value
            elif isinstance(value, StringsMapping):
                yield from value.iterate_over_all_fields(f'{key_prefix}{key}/')

            # Skip unknown types

    def update_from_lines(self, lines: Iterable[str], /) -> None:
        """
        Update this mapping using the given text lines.
        """
        for line in lines:
            name, _, value = line.partition('=')
            value, _, comment = value.partition('///')
            *parts, last = name.split('/')
            mapping = self
            for part in parts:
                next_ = mapping.get(part)
                if next_ is None:
                    mapping[part] = next_ = self.__class__()

                mapping = next_

            mapping[last] = StringField(value.rstrip(), comment.strip())

    @classmethod
    def from_files(cls, /, *filepaths: AnyPath) -> Self:
        """
        Creates an empty mapping and then updates it
        using the contents of the given files in the given order.
        """
        self = cls()
        for path in filepaths:
            with open(path, encoding='utf-8-sig') as f:
                self.update_from_lines(f)

        return self

    def save_to_file(self, path: AnyPath, /) -> None:
        """
        Saves this strings mapping to a file.
        """
        with open(path, 'w', encoding='utf-8-sig') as f:
            for key, field in self.iterate_over_all_fields():
                f.write(f'{key}={field.value}')
                if field.comment:
                    f.write(f' /// {field.comment}')

                f.write('\n')
