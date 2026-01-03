import re
from collections.abc import Iterator
from os import PathLike, fspath
from pathlib import Path
from subprocess import CompletedProcess, run

__all__ = 'SC2MapExtractor',

BATTLE_NET_CACHE_DIR = 'C:\\ProgramData\\Blizzard Entertainment\\Battle.net\\Cache'
GAME_STRINGS_FILENAME = 'GameStrings.txt'
GAME_STRINGS_FILEPATH = f'enUS.SC2Data/LocalizedData/{GAME_STRINGS_FILENAME}'
PATTERN_VALID_MAP_HASH = re.compile(r'[0-9a-f]{64}')


class SC2MapExtractor:
    """
    A class for locating StarCraft 2 maps in Battle.net cache and extracting their contests.
    """
    __slots__ = '_mpq_editor_path', '_working_dir', '_bnet_cache_dir'

    def __init__(
            self,
            mpq_editor_exe: str | PathLike[str],
            /,
            working_dir: str | PathLike[str],
            bnet_cache_dir: str | PathLike[str] = BATTLE_NET_CACHE_DIR,
            ) -> None:
        """
        :param mpq_editor_exe: Path to the executable file of MPQ Editor.
        :param working_dir: Path to the directory where temporary files are stored.
        :param bnet_cache_dir: Path to the directory with Battle.net cache.
        """
        self._mpq_editor_path = fspath(mpq_editor_exe)
        self._working_dir = Path(working_dir)
        self._bnet_cache_dir = Path(bnet_cache_dir)

    def iterate_over_downloaded_maps(self, /) -> Iterator[Path]:
        """
        Scans through Battle.net cache and
        returns an iterator over paths of located StarCraft 2 maps.
        Note: not all paths returned can be opened with MPQ Editor.
        """
        for dirpath, dirnames, filenames in self._bnet_cache_dir.walk():
            for name in filenames:
                if name.endswith('.s2ma'):
                    yield Path(dirpath, name)

    def extract_map_contents(
            self,
            filepath: str | PathLike[str],
            file_to_extract: str,
            /,
            *,
            target_dir: str | PathLike[str] | None = None,
            listfile: str | PathLike[str] | None = None,
            fp: bool = True,
            lower: bool = False,
            open_console: bool = False,
            ) -> CompletedProcess:
        """
        Extracts files from the given map file.
        Returns :class:`CompletedProcess` upon completion.

        :param filepath: Path to the map file.
        :param file_to_extract: Full path of the file inside the map to be extracted.
          This path may contain wildcards to match several files.
          Wildcard ``*`` matches all files.
        :param target_dir: Where to store the extracted files.
          Defaults to a subdirectory inside the configured working directory
          named as the given map file.
        :param listfile: Listfile to use for extraction.
          Defaults to the listfile present in the map.
        :param fp: Whether to preserve the inner file tree structure.
          If set to ``False``, files with the same name are overwritten
          by the last such extracted file.
          Defaults to ``True``.
        :param lower: Whether to name extracted files in lower case.
          Defaults to ``False``.
        :param open_console: Whether to open MoPaQ console when doing the operation.
          If set to ``True``, a console window opens for this operation
          and all text output is captured in the resulting :class:`CompletedProcess`.
          If an error occurs, the console window must be manually closed.
          Defaults to ``False``.
        """
        args = [
            self._mpq_editor_path,
            '/extract' if open_console else 'extract',
            filepath,
            file_to_extract,
            ]
        if target_dir is None:
            target_dir = self._working_dir / Path(filepath).stem

        args.append(target_dir)

        if listfile is not None:
            args.append('/listfile')
            args.append(listfile)

        if fp:
            args.append('/fp')

        if lower:
            args.append('/lower')

        # All files in StraCraft 2 use Neutral (0) locale.
        # https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-lcid/70feba9f-294e-491e-b6eb-56532684c37f
        # if locale is not None:
        #     args.append(f'/locale:{locale}')
        # Output can be captured only if MoPaQ console is opened.
        return run(args, capture_output=open_console)

    def get_map_paths_with_names(self, /) -> dict[Path, str]:
        """
        Scans through Battle.net cache and
        returns a mapping between map paths and their names.
        The result does not contain maps that cannot be opened with MPQ editor,
        doesn't have a name or have an empty one.
        """
        result = {}
        for path in self.iterate_over_downloaded_maps():
            target_dir = self._working_dir
            final_path = target_dir / GAME_STRINGS_FILENAME
            process = self.extract_map_contents(
                path,
                GAME_STRINGS_FILEPATH,
                target_dir=target_dir,
                fp=False,
                )
            if process.returncode == 0 and final_path.is_file():
                name = None
                with final_path.open('r') as f:
                    for line in f:
                        if line.startswith('DocInfo/Name='):
                            _, _, name = line.partition('=')
                            name, _, _ = name.partition('///')
                            name = name.strip()
                            break

                final_path.unlink(True)
                if name:
                    result[path] = name

        return result

    def extract_map_by_hash(self, hash_: str, /) -> Path | None:
        """
        Extracts all files of the map with the given hash
        and returns the path to the directory with these files.

        Return ``None`` if there is no map with such hash or the extraction process failed.
        Raises :class:`ValueError` if the given hash has invalid format.
        """
        if not PATTERN_VALID_MAP_HASH.fullmatch(hash_):
            raise ValueError(f'incorrect hash format; it must be 64 hex digits, got {hash_!r}')

        path = self._bnet_cache_dir / hash_[0:2] / hash_[2:4] / f'{hash_}.s2ma'
        if not path.is_file():
            return None

        process = self.extract_map_contents(path, '*')
        if process.returncode != 0:
            return None

        return self._working_dir / hash_
