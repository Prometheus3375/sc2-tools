__all__ = (
    'MapData',
    'DataEntry',
    # 'AbilityData',
    'UnitData',
    'UpgradeData',
    )

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Self
from xml.etree.ElementTree import Element

from common.types import AnyPath
from common.xml import iterate_root_subelements
from .strings import StringsMapping, create_strings_mapping_from_files


class MapData:
    """
    A container with all necessary map data.
    """
    __slots__ = (
        'dirpath',
        'localized_strings',
        'data',
        )

    def __init__(self, map_dirpath: AnyPath, /) -> None:
        self.dirpath = map_dirpath = Path(map_dirpath)
        localized_strings = {}
        data = {}
        for path in map_dirpath.iterdir():
            if path.suffix.lower() == '.sc2data':
                name = path.stem
                if name.lower() == 'base':
                    path /= 'GameData'
                    for filepath in path.iterdir():
                        if filepath.suffix.lower() == '.xml':
                            # todo
                            for obj in read_catalog(filepath):
                                data[obj.id] = obj
                else:
                    path /= 'LocalizedData'
                    localized_strings[name] = create_strings_mapping_from_files(
                        path / 'TriggerStrings.txt',
                        path / 'ObjectStrings.txt',
                        path / 'GameHotkeys.txt',
                        path / 'GameStrings.txt',
                        )

        self.localized_strings = localized_strings
        self.data = data
        # self.abil_data = abil_data
        # self.unit_data = unit_data
        # self.upgrade_data = upgrade_data
        # self.weapon_data = weapon_data

    @property
    def default_strings(self, /) -> StringsMapping:
        """
        Strings used in enUS locale.
        """
        return self.localized_strings['enUS']


def read_catalog(filepath: AnyPath, /) -> Iterator[DataEntry]:
    """
    Reads an XML file at the given paths and
    returns an iterator over the data entries.
    """
    for element in iterate_root_subelements(filepath):
        entry_cls = DataEntry.tag2class.get(element.tag)
        if entry_cls is not None:
            yield entry_cls.from_element(element)


@dataclass(slots=True)
class DataEntry:
    """
    Base class for all data entries.

    Subclasses must pass argument ``tag`` on subclassing
    or specify attribute ``tag`` in their namespace with a non-empty string as its value.
    """
    id: str

    tag: ClassVar[str]
    """
    XML tag associated with this class.
    """
    tag2class: ClassVar[dict[str, type[DataEntry]]] = {}
    """
    A mapping between XML tags and :class:`DataEntry` subclasses.
    """

    def __init_subclass__(cls, /, *, tag: str = '') -> None:
        # Because specifying slots for a dataclass recreates the underlying class,
        # its tag must be stored in class's namespace, so it can be retrieved during recreation.
        if tag:
            cls.tag = tag
        else:
            tag = cls.tag

        set_cls = cls.tag2class.setdefault(tag, cls)
        if set_cls is not cls:
            # Emit error only if name and module are different to support dataclass recreation.
            if cls.__qualname__ == set_cls.__qualname__ and cls.__module__ == set_cls.__module__:
                cls.tag2class[tag] = cls
            else:
                raise TypeError(
                    f'cannot assign tag {tag!r} to {cls} '
                    f'because this tag is used by {set_cls}',
                    )

    @classmethod
    def from_element(cls, element: Element, /) -> Self:
        """
        Creates a data entry from an XML element.
        """
        raise NotImplementedError


# @dataclass(slots=True)
# class AbilityData(DataEntry, tag=):
#     pass


@dataclass(slots=True)
class UnitData(DataEntry, tag='CUnit'):
    @classmethod
    def from_element(cls, element: Element, /) -> Self:
        return cls(id=element.get('id'))


@dataclass(slots=True)
class UpgradeData(DataEntry, tag='CUpgrade'):
    @classmethod
    def from_element(cls, element: Element, /) -> Self:
        return cls(id=element.get('id'))


@dataclass(slots=True)
class WeaponData(DataEntry, tag='CWeaponLegacy'):
    @classmethod
    def from_element(cls, element: Element, /) -> Self:
        return cls(id=element.get('id'))
