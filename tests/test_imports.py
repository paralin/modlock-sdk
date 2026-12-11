"""Check that the import check finds names a provider stopped exporting."""

import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import convars
import imports
import install

DATA_RVA, DATA_OFFSET = 0x2000, 0x400
ABORT_OLD = "?Abort@CThreadedJob@@QEAA?AW4JobStatus_t@@_N@Z"
ABORT_NEW = "?Abort@CThreadedJob@@QEAA_N_N@Z"


def module(exported: list[str] = (), imported: dict[str, list[str]] = {}) -> bytes:
    """Build a 64 bit PE file with one code section and the given export and import tables."""
    data = bytearray(0x1000)
    used = 0

    def put(raw: bytes) -> int:
        """Place bytes in the data section, returning their address."""
        nonlocal used
        data[used:used + len(raw)] = raw
        rva = DATA_RVA + used
        used += (len(raw) + 7) & ~7
        return rva

    directories = [(0, 0), (0, 0)]
    if exported:
        names = [put(name.encode() + b"\0") for name in exported]
        table = put(b"".join(struct.pack("<I", rva) for rva in names))
        # Characteristics, time, version, name, base, function and name counts,
        # then the function, name and ordinal tables.
        directories[0] = (put(struct.pack("<10I", 0, 0, 0, 0, 1, len(names), len(names), 0, table, 0)), 40)
    if imported:
        rows = b""
        for dll, symbols in imported.items():
            hints = [put(b"\0\0" + symbol.encode() + b"\0") for symbol in symbols]
            lookup = put(b"".join(struct.pack("<Q", rva) for rva in hints) + struct.pack("<Q", 1 << 63 | 7) + bytes(8))
            rows += struct.pack("<5I", lookup, 0, 0, put(dll.encode() + b"\0"), lookup)
        directories[1] = (put(rows + bytes(20)), len(rows) + 20)

    header = bytearray(0x400)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 0x3C, 0x40)
    header[0x40:0x44] = b"PE\0\0"
    struct.pack_into("<H", header, 0x46, 2)
    struct.pack_into("<H", header, 0x54, 0xF0)
    struct.pack_into("<H", header, 0x58, convars.PE32_PLUS)
    for index, (rva, size) in enumerate(directories):
        struct.pack_into("<II", header, 0x58 + 112 + 8 * index, rva, size)
    for index, (rva, size, offset, flags) in enumerate(((0x1000, 0x200, 0x200, convars.SCN_EXECUTE),
                                                        (DATA_RVA, len(data), DATA_OFFSET, 0))):
        struct.pack_into("<4I", header, 0x148 + index * 40 + 8, size, rva, size, offset)
        struct.pack_into("<I", header, 0x148 + index * 40 + 36, flags)
    return bytes(header[:0x200]) + b"\xc3".ljust(0x200, b"\xcc") + bytes(data)


class ImportsTest(unittest.TestCase):
    """Pair modules the way the toolkit's directory does."""

    def test_reads_names_back(self) -> None:
        image = convars.Image(module([ABORT_OLD, "CreateInterface"], {"Tier0.dll": [ABORT_OLD]}))
        self.assertEqual(imports.exports(image), {ABORT_OLD, "CreateInterface"})
        self.assertEqual(imports.imports(image), {"tier0.dll": [ABORT_OLD]})

    def test_names_an_import_the_provider_lacks(self) -> None:
        layout = {
            "game/bin/win64/tier0.dll": module([ABORT_OLD]),
            "game/bin/win64/engine2.dll": module(["CreateInterface"], {"tier0.dll": [ABORT_OLD]}),
            "game/bin/win64/tools/hammer.dll": module([], {"tier0.dll": [ABORT_NEW],
                                                           "engine2.dll": ["CreateInterface"],
                                                           "kernel32.dll": ["Sleep"]}),
            # Outside game/bin/win64, so neither a provider nor checked.
            "game/citadel/bin/win64/tier0.dll": module([ABORT_NEW], {"tier0.dll": ["Unknown"]}),
        }
        self.assertEqual(imports.missing(layout),
                         [imports.Missing("game/bin/win64/tools/hammer.dll", "game/bin/win64/tier0.dll",
                                          ABORT_NEW)])

    def test_skips_files_that_are_not_modules(self) -> None:
        layout = {"game/bin/win64/tier0.dll": b"not a module",
                  "game/bin/win64/engine2.dll": module([], {"tier0.dll": [ABORT_OLD]})}
        self.assertEqual(imports.missing(layout), [])

    def test_installer_names_the_tool_that_will_not_start(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            sources = {}
            for name, data in (("game/bin/win64/tier0.dll", module([ABORT_NEW])),
                               ("game/bin/win64/tools/hammer.dll", module([], {"tier0.dll": [ABORT_OLD, "Other"]})),
                               ("game/bin/win64/tools/met.dll", module([], {"tier0.dll": [ABORT_NEW]}))):
                sources[name] = Path(temp) / name.replace("/", "_")
                sources[name].write_bytes(data)
            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                install.check_imports(sources)
        self.assertEqual(report.getvalue().splitlines(), [
            f"Hammer will not work: hammer.dll needs {ABORT_OLD} and 1 more from tier0.dll, which this "
            "build does not export. A game update changed it; see Pinned Dota depots in REPRODUCING.md."])


if __name__ == "__main__":
    unittest.main()
