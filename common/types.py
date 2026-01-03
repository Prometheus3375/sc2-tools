__all__ = 'AnyPath',

from os import PathLike

type AnyPath = str | PathLike[str]
