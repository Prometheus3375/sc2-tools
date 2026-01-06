__all__ = (
    'StringField',
    'StringsMapping',
    'create_strings_mapping_from_files',
    'update_strings_mapping_with_lines',
    'save_strings_mapping_to_file',
    )

from collections.abc import Iterable
from dataclasses import dataclass

from common.types import AnyPath


@dataclass(slots=True)
class StringField:
    """
    A class representing a single string field.
    """
    value: str
    comment: str


type StringsMapping = dict[str, StringField]
"""
A mapping representing string variables in StarCraft 2.
"""


def create_strings_mapping_from_files(*filepaths: AnyPath) -> StringsMapping:
    """
    Creates an empty strings mapping and then updates it
    using the contents of the given files in the given order.
    """
    self = {}
    for path in filepaths:
        with open(path, encoding='utf-8-sig') as f:
            update_strings_mapping_with_lines(self, f)

    return self


def update_strings_mapping_with_lines(self: StringsMapping, lines: Iterable[str], /) -> None:
    """
    Update the given mapping using the given text lines.
    """
    for line in lines:
        name, _, value = line.partition('=')
        value, _, comment = value.partition('///')
        self[name] = StringField(value.rstrip(), comment.strip())


def save_strings_mapping_to_file(self: StringsMapping, filepath: AnyPath, /) -> None:
    """
    Saves the given strings mapping to a file.
    """
    with open(filepath, 'w', encoding='utf-8-sig') as f:
        for name, field in self.items():
            f.write(f'{name}={field.value}')
            if field.comment:
                f.write(f' /// {field.comment}')

            f.write('\n')
