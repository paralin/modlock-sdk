"""Find the functions a toolkit module imports by name that its provider lacks.

The toolkit mixes modules from two games' depots in one directory. Windows binds
each import by name when it loads a module, and a module whose import is missing
does not load at all, so the tool that needs it fails to start with only a
system error box. A build of either game can rename an export, as Dota's tier0
once did with CThreadedJob::Abort, so the installer checks every pairing on each
run and names the tool that will not start.

Only imports between the toolkit's own modules in game/bin/win64 are checked.
Imports by ordinal and imports from Windows itself are skipped.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import PurePosixPath

import convars

BINARIES = PurePosixPath("game/bin/win64")
EXPORT_DIRECTORY = 0
IMPORT_DIRECTORY = 1
ORDINAL_FLAG = 1 << 63


@dataclass(frozen=True)
class Missing:
    """An import by name that the providing module does not export."""

    module: str
    provider: str
    symbol: str


def directory(image: convars.Image, index: int) -> int | None:
    """Return the file offset of a data directory, or None when the module has none."""
    header, = struct.unpack_from("<I", image.data, 0x3C)
    rva, = struct.unpack_from("<I", image.data, header + 24 + 112 + 8 * index)
    return image.offset(rva) if rva else None


def text(image: convars.Image, rva: int) -> str:
    """Read the NUL terminated name at an address."""
    start = image.offset(rva)
    if start is None:
        raise convars.Unsupported("a name lies outside its sections")
    return image.data[start:image.data.index(b"\0", start)].decode("latin-1")


def exports(image: convars.Image) -> set[str]:
    """Return the names a module exports."""
    table = directory(image, EXPORT_DIRECTORY)
    if table is None:
        return set()
    count, = struct.unpack_from("<I", image.data, table + 24)
    names = image.offset(struct.unpack_from("<I", image.data, table + 32)[0])
    if names is None:
        raise convars.Unsupported("its export names lie outside its sections")
    return {text(image, struct.unpack_from("<I", image.data, names + 4 * i)[0]) for i in range(count)}


def imports(image: convars.Image) -> dict[str, list[str]]:
    """Return the names a module imports, by the lowercase file name of their provider."""
    found: dict[str, list[str]] = {}
    row = directory(image, IMPORT_DIRECTORY)
    while row is not None:
        lookup, _, _, name, thunk = struct.unpack_from("<5I", image.data, row)
        if not name:
            break
        symbols = found.setdefault(text(image, name).lower(), [])
        entry = image.offset(lookup or thunk)
        while entry is not None:
            value, = struct.unpack_from("<Q", image.data, entry)
            if not value:
                break
            if not value & ORDINAL_FLAG:
                # The hint word comes before the name.
                symbols.append(text(image, (value & 0x7FFFFFFF) + 2))
            entry += 8
        row += 20
    return found


def missing(modules: dict[str, bytes]) -> list[Missing]:
    """List every import between modules of game/bin/win64 that its provider lacks.

    modules maps toolkit paths to file contents. A module this cannot read is
    skipped, as Windows' own error names it if it fails to load.
    """
    providers = {path.name.lower(): name for name in modules
                 if (path := PurePosixPath(name)).parent == BINARIES}
    images: dict[str, convars.Image | None] = {}

    def image(name: str) -> convars.Image | None:
        if name not in images:
            try:
                images[name] = convars.Image(modules[name])
            except convars.Unsupported:
                images[name] = None
        return images[name]

    exported: dict[str, set[str] | None] = {}
    found = []
    for name in sorted(modules):
        if not name.endswith((".dll", ".exe")) or not PurePosixPath(name).is_relative_to(BINARIES):
            continue
        importer = image(name)
        if importer is None:
            continue
        try:
            table = imports(importer)
        except (convars.Unsupported, struct.error, ValueError):
            continue
        for dll, symbols in table.items():
            provider = providers.get(dll)
            if provider is None or (source := image(provider)) is None:
                continue
            if provider not in exported:
                try:
                    exported[provider] = exports(source)
                except (convars.Unsupported, struct.error, ValueError):
                    exported[provider] = None
            if exported[provider] is None:
                continue
            found += [Missing(name, provider, symbol) for symbol in symbols
                      if symbol not in exported[provider]]
    return found
