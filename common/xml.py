__all__ = 'iterate_root_subelements',

from collections.abc import Iterator
from xml.etree.ElementTree import Element, ParseError, XMLPullParser

from common.types import AnyPath


def iterate_root_subelements(filepath: AnyPath, /) -> Iterator[Element]:
    """
    Reads an XML file at the given paths and
    returns an iterator over the elements of its root tag.
    """
    parser = XMLPullParser(['start', 'end'])
    root: Element | None = None
    with open(filepath, 'rb') as f:
        for line in f:
            parser.feed(line)
            for event, element in parser.read_events():
                match event:
                    case 'start':
                        # Set root element
                        if root is None:
                            root = element

                    case 'end':
                        if len(root) > 0 and element is root[0]:
                            del root[0]
                            yield element

        try: parser.close()
        except ParseError: pass
