# Modlock Tools

A Windows toolkit for making Deadlock maps, models, and UI with Hammer,
ModelDoc, and Source Filmmaker. It runs the Dota 2 Workshop Tools editors on
Deadlock's engine and compiler, with Deadlock's asset packages mounted. It edits and compiles assets; it does not
run Deadlock itself.

**Early developer release.** Map compilation works, with baked lighting in
Deadlock's current layout. The editors are not yet tested on this toolkit, nor
are Deadlock's materials in the editor viewport, map playtests,
Deadlock-specific ModelDoc events, and SFM renders.

## Requirements

- Windows 10 or 11, x64, with a DirectX 11 GPU and current drivers.
- An ASCII path such as `$HOME\modlock-tools`, without `%`, `!`, or quotes.
  Spaces work.
- About 40 GB free if Deadlock's packages are copied. When the toolkit is on
  the same drive as Deadlock, the installer links them instead and the toolkit
  needs about 3 GB.

## Install and update

Run this in PowerShell:

```powershell
irm https://raw.githubusercontent.com/paralin/modlock-sdk/master/install.ps1 | iex
```

To update after a game update, run `Update.cmd` in the toolkit. Your addons and
edits to the sample addon are kept.

### From an offline bundle

For a machine that cannot reach Steam, pack an installed toolkit into an
offline bundle on another machine; the source's `REPRODUCING.md` explains how.
Bundles contain Valve's files, so they are not published. A bundle has one
`modlock-tools-<version>-windows-x64.zip`, several numbered
`modlock-assets-<version>-NNN.zip` parts, `Install.ps1`, `release.json`, this
README, and `SHA256SUMS`. Copy all of them into one folder. Each ZIP is a
separate archive; the installer extracts them all into one directory. Then run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1 -Destination $HOME\modlock-tools
```

The installer checks every ZIP and every extracted file against `release.json`
before it moves the finished directory into place. It stops if the destination
exists, so it never overwrites your work. If a ZIP is missing or damaged,
copy that one again and rerun. After an interrupted install, delete the
`.modlock-install-*` folder next to the destination before retrying.

## Open the tools

Double-click one of these in the toolkit directory:

- `Hammer.cmd` opens the map editor with the `modlock_sample` addon.
- `ModelDoc.cmd` opens the sample cube, `models/probe.vmdl`.
- `SFM.cmd` opens Source Filmmaker.

Run them from a normal Windows desktop session; a remote SSH session cannot
create the DirectX device. The first start takes a while as the tools index the
assets. Steam does not need to be running.

Put addon sources under `content/citadel_addons/<addon>/`. Compiled files go
under the matching `game/citadel_addons/<addon>/`. To work on another addon,
copy a `.cmd` file and change its `-addon` option. Deadlock's packages are in
`game/citadel_assets/`; leave them unchanged and keep your work in your addon.

Valve ships Deadlock's assets compiled, without their sources. The asset
browser lists them, and maps and models can use them as they are, but an
editor opens only a source file, so opening a stock map, model or material
reports "No corresponding content file!". Start a new map or model in your
addon instead. To start from a stock asset, decompile it with
[Source 2 Viewer](https://valveresourceformat.github.io/) (Decompile & Export)
into your addon's `content/citadel_addons/<addon>/` folder. Keep its relative
path to replace the stock asset in your addon, or give it a new name to make
your own. A decompiled stock map is for reference: it has lost its world
geometry and authoring data, and does not recompile into a map Deadlock loads.

To compile the sample cube by hand, run this in PowerShell in the toolkit
directory:

```powershell
$sdk = (Get-Location).Path
Push-Location "$sdk\game\bin\win64"
& .\resourcecompiler.exe -game "$sdk\game\citadel" -i "$sdk\content\citadel_addons\modlock_sample\models\probe.vmdl" -nop4 -f
Pop-Location
```

It writes `game/citadel_addons/modlock_sample/models/probe.vmdl_c`. The same
command compiles the sample Panorama layout, `panorama/layout/probe.xml`.

A map compiles the same way after its materials. For a map saved as
`maps/mymap.vmap` in your addon:

```powershell
Push-Location "$sdk\game\bin\win64"
& .\resourcecompiler.exe -game "$sdk\game\citadel" -i "$sdk\content\citadel_addons\modlock_sample\maps\mymap.vmap" -nop4 -fshallow -world -phys -vis -bakedlighting -bakelighting
Pop-Location
```

It writes `game/citadel_addons/modlock_sample/maps/mymap.vpk`. The game also
needs the map's compiled materials, so pack them into that archive before
copying it to Deadlock's `game/citadel/maps/`. The compiler needs a graphics
device for materials, so run it in a desktop session.

## Known limits

Hammer's entity list adds 104 classes seen in Deadlock's shipped maps to
Valve's base set. It includes only the properties those maps use. ModelDoc has
generic model settings and lacks Deadlock's animation events.

Materials compile with Deadlock's own shaders, such as `pbr` and
`environment_*`. Dota and CS2 world shaders are not in the toolkit and Deadlock
lacks them. A file that compiles here may still fail in Deadlock, so test it in
the game.

The map compile bakes lighting on the GPU through Vulkan, so it needs a GPU
with Vulkan ray tracing. It writes Deadlock's current lightmap layout. Use
static lights: stationary lights need a precomputed shadow atlas the toolkit
cannot bake yet, and light nothing.

If Windows reports a missing Microsoft runtime DLL, install the
[Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).

## Reporting a problem

Include the tool, what you did, the asset path, the error you saw, and
`game/citadel/console.log` from that run. For a compiler error, include its
console output.

To uninstall, move your addon sources and SFM sessions elsewhere, then delete
the toolkit directory.

## Source

The source is at <https://github.com/paralin/modlock-sdk>. Its
`REPRODUCING.md` explains how the toolkit is built.
