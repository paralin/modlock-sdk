# How Modlock Tools is built

Most people only need the one-line install in the [README](README.md). This
file explains what the installer does, how a release is made, and where the
toolkit's layout came from.

## What the toolkit contains

The toolkit runs the Dota 2 Workshop Tools editors on Deadlock's engine, as a
content project for Deadlock. Deadlock's tools ship without editors, and
Dota's are recent Valve releases. It has these parts:

- Dota 2's tools from three Dota depots: `game/bin`, the editors' `game/core`,
  and `content/core`. Dota's lighting tool is renamed `vrad3_base.exe`, and
  its library is placed as both `vrad3.dll` and `vrad3_base.dll`: the
  launcher loads the library named after its own file, and the tool loads
  `vrad3.dll`.
- Deadlock's engine, resource compiler and their libraries from
  `game/bin/win64`, which replace Dota's copies, and Deadlock's core shader
  packages, which replace Dota's in `game/core`.
- Deadlock's core package, mounted as `game/core_deadlock`, and its asset
  packages, map packages and game shader packages, mounted as
  `game/citadel_assets`. Deadlock's game code is left out.
- Two texture compression libraries from CS2, `bc7e.dll` and
  `ispc_texcomp.dll`, which Deadlock's compiler loads and neither Deadlock nor
  Dota ships.
- Deadlock's own `gameinfo.gi`, which the installer changes for the toolkit.
- Files from this repository: the launcher, the lighting tool wrapper, the
  changes to `gameinfo.gi`, the entity definitions, a sample addon, and the
  `.cmd` shortcuts.

[`profiles/toolkit.json`](profiles/toolkit.json) lists each depot and maps the
depot path prefixes it takes to toolkit paths, or to several for a file needed
under more than one name; the longest matching prefix decides where a file
goes. [`scripts/toolkit.py`](scripts/toolkit.py) applies that map and lists
the files this repository adds.

## Installing and updating

[`scripts/install.py`](scripts/install.py) runs the same steps on a first
install and on every update:

1. Find the depots this machine already has. Steam records each installed
   depot and its manifest ID in `steamapps/appmanifest_<app>.acf`, and keeps
   the manifest in `depotcache/`. The manifest lists every file in the depot,
   so the installer reads the current file list without logging in.
2. Download every other depot with [DepotDownloader], at the manifest the
   profile pins if it pins one; see [Pinned Dota depots](#pinned-dota-depots).
   An installed depot at another manifest is downloaded too. Each depot gets
   its own folder in `.cache/depots/`, and DepotDownloader fetches only the
   files that changed since the last run. Valve requires a Steam login for these depots.
   The first download shows a QR code for the Steam mobile app; later runs
   reuse the saved login.
3. Place the selected files. Depots are applied in profile order, so a later
   depot's copy of a file replaces an earlier one's. Asset packages are hard
   linked (or symbolically linked) to their source, so they take no extra
   space; other files are copied. A file that already matches is skipped.
   Shader packages are the exception: the editors' asset system reads every
   package in a game directory other than `pak01` as a map, and reports a
   split shader package's `_000` archive as corrupt. The installer writes each
   shader package as one file, its archives' data moved into the index, on
   every run.
4. Remove the Valve files the last run placed that the current depots no longer
   have. `.cache/installed.json` records the placed files and the depot
   manifest IDs they came from, and is marked complete only once everything
   the run wrote is on disk. A run that finds it incomplete, after a crash or
   power loss, checks every downloaded file against Steam's checksums and
   copies every placed file again.
5. Bring every module onto tier0's console variable numbering; see
   [Console variable numbering](#console-variable-numbering).
6. Build the launcher and the lighting tool wrapper, and write this
   repository's files. The sample addon is written only if it is missing, so
   your edits to it are kept. A file that already holds the right contents is
   left alone, so a run with no game update changes nothing in the toolkit
   beyond `.cache/installed.json`.

When Valve ships a new version, run the installer again (or `Update.cmd` in
the toolkit) to apply the difference.

[DepotDownloader]: https://github.com/SteamRE/DepotDownloader

## Pinned Dota depots

Dota's modules and Deadlock's `tier0.dll` must agree on every function one
imports from the other, and Dota updates on its own schedule. Dota build 6978
(2026-11-18) changed `CThreadedJob::Abort` to return `bool`, while Deadlock's
`tier0.dll` still exports the version returning `JobStatus_t`. Windows then
refuses to load `assetrename.dll` and the other tools that import it, and
names the missing entry point. The profile therefore pins Dota's three
depots to the manifests of Dota build 6976 (2026-11-17), a build before
that change. Its `pinned` note gives the reason.

Move the pins forward once Deadlock's `tier0.dll` exports the `bool` form, or
once the installer rewrites that import. The installer checks every pairing on
each run: [`scripts/imports.py`](scripts/imports.py) reads each module in
`game/bin/win64` and its `tools` directory, and the installer names each tool
whose module imports a name its provider in `game/bin/win64` does not export.
Against Deadlock build 6911, the pinned layout's 128 modules have no missing
import, and the same layout with a `tier0.dll` that lacks the `JobStatus_t`
form reports 11. Before moving the pins, install with the new manifests and
read that report.

## The content project

The installer writes `game/citadel/gameinfo.gi` from the installed game's own
file, so Valve's renderer, editor and compiler settings reach the editors on
each update. It applies the changes in
[`metadata/citadel-tools-gameinfo.gi`](metadata/citadel-tools-gameinfo.gi): each
section there merges into the game's section key by key, and each value inside
a section replaces the game's whole. The search path list replaces the game's,
including any search path another program added to the game's file: Deadlock's
packages, with `core_deadlock` ahead of the editors' `core`, and both `Game
core` and `Mod core`, since the default key bindings need the second.
`LayeredOnMod core` keeps Valve's render defaults. The game's post-build steps
are left out, since the PvE navigation cache step crashes without the game's
code. `HasModAppSystems 0` keeps Deadlock's game code unloaded, which leaves out
the precomputed shadow atlas that stationary lights need. `SteamAudioEnabled 0`
keeps the game's Steam Audio runtime out of the editors, since Hammer crashes on
its first frame with it. `UserSettingsPathID MOD` points the editors' settings
at `game/citadel/cfg` instead of the player's Steam profile folder, and the
`RenderSystem` keys ask Vulkan for the descriptor indexing that the GPU lighting
tool's scene descriptors need. The game's `BakedLighting` block selects the
version 5 lightmap channels; without it a map compile skips the bake and writes
no lightmaps.

Valve does not ship an entity definition file for Deadlock's tools.
[`metadata/citadel.fgd`](metadata/citadel.fgd) adds 104 entity classes found in
242 entity lumps across 218 Deadlock map packages to Valve's base definitions.
These are the classes and properties the shipped maps use, so some valid
options are missing. The packages come from more than one game build, so a
class stays available after Valve removes the map that used it.
[`metadata/entity-sources.json`](metadata/entity-sources.json) lists each
package and lump by hash.

To refresh it after a game update, build `tools/EntityMetadata` against
[ValveResourceFormat], run it over the current build's map packages, and merge
the result. The merge keeps every class `citadel.fgd` already declares and every
lump `entity-sources.json` already lists, so it needs no earlier build's maps.

```sh
dotnet build tools/EntityMetadata/EntityMetadata.csproj -c Release \
  -p:ValveResourceFormatProject=<ValveResourceFormat checkout>/ValveResourceFormat/ValveResourceFormat.csproj
dotnet tools/EntityMetadata/bin/Release/net10.0/EntityMetadata.dll \
  .tmp/map-entities $(find <toolkit>/game/citadel_assets/maps -name '*.vpk' | sort)
python3 scripts/entity_fgd.py .tmp/map-entities --core <toolkit>/game/core \
  --output metadata/citadel.fgd --receipt metadata/entity-sources.json
```

[ValveResourceFormat]: https://github.com/ValveResourceFormat/ValveResourceFormat

## The launcher and the lighting tool wrapper

[`tools/sdk_launcher.c`](tools/sdk_launcher.c) loads the engine next to it and
calls its `Source2Main` with the `citadel` project.
The `.cmd` launchers pass `-danger_mode_ignore_schema_mismatches`. The editors
are Dota's and the compiler Deadlock's, and their animation libraries disagree
on one class, `CNmSoundEvent`, so the engine's schema check would abort the
editors. With the switch on, the engine logs each mismatch and carries on. The
engine looks the switch up by the MurmurHash2 of its name (seed `0x31415926`,
lowercase, dash included), `0xd96c98b0`, so any name with that hash works,
including the `-ignaaw0gjr0` of earlier toolkits. The resource compiler and the
lighting tool compile models and maps without it, so they need no switch of
their own.

[`tools/vrad3_shim.c`](tools/vrad3_shim.c) is installed as `vrad3.exe`, where
the resource compiler looks for the lighting tool. Deadlock's compiler writes a
version 5 lighting script, which asks for a luminance direction lightmap that
Dota's lighting tool cannot write. The wrapper rewrites those commands into the
red, green and blue direction lightmaps it can write, runs Dota's tool as
`vrad3_base.exe`, and then combines the three into the luminance lightmap,
weighting each color's direction by its share of the luminance.

[`scripts/build_programs.py`](scripts/build_programs.py) builds both with Zig
0.16.0. The build strips debug records, which would otherwise embed details of
the build machine, so every host produces the same files:

| Program | SHA-256 |
| --- | --- |
| `sdk-launcher.exe` | `04b79688dc315ac893134434ee7ce6d7b8c04613df657b07aec3928c3829e92c` |
| `vrad3.exe` | `39dc1a5ca054897892ba409db3069eca06e108c4f250210fc9570dc64f6bb22e` |

## Console variable numbering

Every module that declares console variables links its own table of types and
agrees with tier0 on a number for each type. Deadlock's engine added `int8` and
`uint8` after `bool`, so each later type moved up by two, and Dota's modules
still carry the old numbers. tier0 stops the process on a shared name declared
under another number, and binds any other name to the wrong type.

[`scripts/convars.py`](scripts/convars.py) reads the row count of each module's
table and of tier0's. The installer changes a module only when the two differ:
16 rows against 18. The change is on disk, in the toolkit's own copy, because
Hammer starts the resource compiler and the lighting tool directly, and each of
them loads these modules too. It keeps the module's table and its old numbers.
The routine that declares a variable hands tier0 the engine's number, and each
load of the type from tier0's entry turns it back into the module's number
before it indexes the table. Compiled numbers are not touched, so a default of 3
stays 3 when an `int32` becomes type 5. The file keeps its size, and the installer
gives it the time of its Valve source.

The copy is worked out again from its Valve source on every run and written only
if it differs, so an engine update that changes the numbering carries through,
and a game update that makes the two vendors agree puts the stock file back. A
module whose code does not have the expected structure stays stock, and the
install says which editor or step that costs. Files in Steam's folders are never
changed, and Valve's files are never published. The engine does not check
signatures on these modules: the changed copies load with or without
`-insecure`, in the editors and in a compiler started by hand.

## Offline bundles

An offline bundle is a set of ZIPs for a machine that cannot reach Steam. It
contains Valve's files, so it is for your own machines and is not published.
To make one, install the toolkit, then pack it:

```sh
python3 scripts/release_bundle.py --toolkit ~/modlock-tools \
  --revision "$(git rev-parse HEAD)" --output output/release/$(cat VERSION)
```

The tools and project files go into one ZIP; the asset packages are split
into ZIPs of at most 2 GiB each. `release.json` records the depot manifest IDs,
the source revision, and the SHA-256 of every member. `bundle/Install.ps1`
checks those hashes before it installs. Members are written in a fixed order
with fixed timestamps and permissions, so the same inputs, Python, and zlib
produce the same ZIPs.

## Checking a toolkit

Two scripts check a toolkit on Windows. `scripts/compiler_probe.py` compiles
the sample model, a `pbr` material, or the Panorama layout twice and records the output hashes. Run
it on a copy of the toolkit, since it adds a new addon each time:

```sh
python scripts/compiler_probe.py --sdk <toolkit> --mod citadel --kind model \
  --addon model_probe --report reports/model.json
```

On Linux, the probe runs the compiler through Proton in a new prefix. It needs
a graphical `DISPLAY`, the `proton` script, and the Steam client directory:

```sh
python3 scripts/compiler_probe.py --sdk <toolkit> --mod citadel --kind model \
  --addon model_probe --report reports/model.json \
  --proton "<Steam library>/steamapps/common/Proton - Experimental/proton" \
  --steam ~/.steam/steam
```

`scripts/editor_probe.py` opens Hammer, ModelDoc, and SFM on an interactive
desktop, records their windows, loaded modules and console output, then closes
them. Run it from the signed-in desktop session, since an SSH session cannot
create the editors' DirectX device:

```sh
python scripts/editor_probe.py --sdk <toolkit> --reports reports/editors --addon model_probe
```

## Where the layout came from

The toolkit rebuilds the community
[CSDK 12](https://deadlockmodding.pages.dev/modding-tools/csdk-12) toolkit
from Valve's own depots. To find the layout, we hashed every file in the
community `Reduced_CSDK_12` archive (SHA-256
`b5e2bfa958fcceb7bc2e6f0e9723edc914dcb9dcbfdd9717bca42dde482e93af`) and
searched the CS2 and Deadlock depot manifests for the same files. Valve's
depots supplied 8,064 of its 10,864 files. The others include older Valve
binaries we could not locate, changed configuration, and community additions.
The current Valve tools replace the older binaries, and this repository's
launcher, `gameinfo.gi` and entity definitions replace the community files. No file from the archive is used.

The later CSDK 13 makes three changes that this toolkit leaves out. It shows
vdata files in the asset browser, but without Deadlock's game code no schema
describes them, so an editor would open them without their fields. It adds
the `sh2_r`, `sh2_g` and `sh2_b` lightmap channels, but the game's own
`BakedLighting` block bakes only `directional_irradiance_sh2_dc` and
`directional_irradiance_sh2_lum`, so its shaders may never read the color
channels. And it loads Deadlock's game code into the editors through a
modtools stub, which signs the game's client in to Steam as the player and
breaks when the game updates; `HasModAppSystems 0` in
[`metadata/citadel-tools-gameinfo.gi`](metadata/citadel-tools-gameinfo.gi)
keeps that code out.

The matching scripts, the hash inventory and the per-file recipes are in the
`0.0.1` tag.
