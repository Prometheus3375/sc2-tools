__all__ = 'iterate_over_all_subclasses',

from collections.abc import Iterator


def iterate_over_all_subclasses(cls: type, /) -> Iterator[type]:
    """
    Returns an iterator over all subclasses of the given class.
    Descendants that inherit from multiple other descendants are also yielded multiple times.

    **Note**: subclasses inside not imported modules are not yielded.
    """
    for sub in cls.__subclasses__():
        yield sub
        yield from iterate_over_all_subclasses(sub)
