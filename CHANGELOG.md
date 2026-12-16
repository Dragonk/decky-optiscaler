# Changelog

## [0.0.38] - 2026-12-16

### Fixed

- **Nexus Launcher 0.6 (native Rust/Slint) is supported.** The native launcher
  moved its profile to `~/.local/share/nexus/profile`; the Electron profile in
  `~/.config/xodus-nexus` is now a legacy import source. It also names Steam
  shortcuts with the install-receipt id (`9NK8947Z28XL-decb…`) instead of the
  old 16-hex id, so the plugin now reads both profile layouts, resolves a
  shortcut through the `rust-install-<id>.json` receipts, and follows
  `--profile` as well as `--nexus-profile`.
- **Games in any hand-added Nexus library are found.** Nexus lets you point it
  at several game folders; a receipt records the library a game was installed
  into, so a game on an SD card or second drive resolves to its own folder
  instead of the built-in library.
- **A saved target that no longer exists is not kept.** When a game moves to
  another library (or was migrated from the Electron launcher), the plugin
  picks the new executable folder instead of installing into the old one.
- The Nexus notes no longer claim Steam's launch options are ignored: the
  native launcher keeps them, while the plugin still leaves Nexus's own launch
  line untouched.

## [0.0.37] - 2026-12-15

### Fixed

- **Nexus games target the folder of the executable that actually renders
  them.** Nexus's state records the executable it launches, and for packaged
  titles that can be a small launcher stub at the install root — Aphelion's
  recorded `PIO-WinGDK-Shipping.exe` is 370 KB next to the real 182 MB game in
  `PIO/Binaries/WinGDK`. For Nexus games the exe scan now outranks that stub,
  so OptiScaler is installed next to the renderer, where the launch view
  mirrors it and Wine loads it.
- **An OptiScaler install beside the stub is reported instead of treated as
  installed.** The panel says a copy sits where Nexus never loads it and names
  the folder the game actually runs from, rather than showing a working-looking
  install that is inert.

## [0.0.36] - 2026-12-14

### Fixed

- **Nexus Launcher games are set up as `dxgi.dll`, whatever the wiki says.**
  Nexus discards the `WINEDLLOVERRIDES` that Steam passes its shortcuts and
  forces its own `dxgi` override, so a proxy installed under another name
  (for example `winmm.dll`) is never loaded: OptiScaler does not run, no
  watermark appears, and live control reads "not connected". The plugin now
  recognises a Nexus game from the launcher's own `launcher-state.json` (and
  from the shortcut that started it), builds its automatic plan around
  `dxgi.dll`, preselects it in the install panel, and says plainly when an
  existing install uses a name Nexus will not load. Nexus games also skip the
  Steam launch-options step, which cannot affect them.

## [0.0.35] - 2026-12-07

### Added

- **The UI now speaks Simplified Chinese as well as English and Polish,
  following the Steam client language.** `zh`, `zh-CN`, `zh-SG`, `zh-Hans`
  and Steam's `schinese` select the new dictionary - 671 strings covering
  every panel, prompt and status line. Traditional Chinese locales stay
  English, Polish keeps its existing priority when the two language signals
  disagree, and a missing key still falls back to the English source.
  Contributed by @flyhunterl (#1).

## [0.0.34] - 2026-12-06

### Fixed

- **Launcher-aware install paths now resolve the real game folder across
  drives.** Windows drive letters are mapped through the Proton prefix's own
  `dosdevices` links instead of always `drive_c`, so a Ubisoft, Epic, EA or GOG
  game on an SD card or second drive no longer falls through.
- **No more wrong-game fallback.** When a store id or title is supplied and
  matches nothing, the resolver returns no folder instead of the only entry it
  happens to see. That single-entry fallback could install OptiScaler into a
  different game on the same prefix.
- **Nexus Launcher's own shortcut is refused.** It no longer resolves to the
  shared games root, where the UI could pick an arbitrary game. A Nexus game
  whose recorded executable is missing is also refused instead of guessed.
- **EA, Amazon and GOG shortcuts are exact.** `EALaunchHelper.exe` is
  recognised, EA Desktop containers are not offered as games, Amazon
  `amazon-games://play/<asin>` and its install database are read, and GOG
  Galaxy's `/gameId=` + `/path=` form is used directly.
- **Heroic games resolve without `GamesConfig`.** The resolver reads Heroic's
  per-store installed records and sideload library, including nested install
  paths.
- **Nexus custom profiles and offline views.** Direct `--launch-game` shortcuts
  honour `--nexus-profile`, and `xodus-offline-*` fallback views are found.
- **Unreal GDK builds.** `Binaries/WinGDK` is scored like `Win64` for PC Game
  Pass titles.

### Changed

- `package.json` now declares `Dragonk/decky-optiscaler` instead of the
  upstream repository, so DeckyHub can verify this fork's installed copy.

Newest first. Each release ships `Decky OptiScaler.zip` for Decky Loader's
*Install from URL* (Developer mode), and bundles **OptiScaler 10.0.0-pre1** (nightly 2026-11-16).

## [0.0.33] - 2026-12-05

### Fixed

- **Star Wars Outlaws is back on FSR 4.1.2.** The 0.0.32 profile defaulted to
  FSR 3.1 as an overly cautious fallback. The successful device run used the
  2026-11-16 payload with FSR 4 Lite (`Fsr4GpuSupport=4`, `Fsr4Model=3`,
  `UpscalerIndex=0`) and printed `fsr4l-i8 upscale 4.1.2`; that is the default
  again. The Vulkan overlay, live ASI, FSR 3.1/FidelityFX input hooks,
  spoofing and fakenvapi stay off, because those were the crash paths. FSR 3.1
  remains a manual fallback in Basic settings. The FSR 4.1.2 model lives in
  the bundled FidelityFX DLL, which is unchanged; the payload is the
  2026-11-16 build because the 2026-12-04 one crashed the game.

### Changed

- **A profile revision applies its upscaler default once.** Updating from
  0.0.32 switches Outlaws back to FSR 4.1.2 on the next plugin start without a
  reinstall, while a later manual upscaler choice is preserved.

## [0.0.32] - 2026-12-05

### Fixed

- **The bundled OptiScaler is back on the 2026-11-16 nightly (`1e568bb3`).**
  The 2026-12-04 nightly (`9e0e8b71`) crashes Star Wars Outlaws inside
  `FFXFeatureDx12::EvaluateInternal` — a page fault writing to `null+0xc` at
  `OptiScaler.dll+0x307DA2` — even with `OverlayMenu=false`. The previous
  nightly runs the same game with FSR 3.1 and the overlay off. The launcher and
  path fixes from 0.0.30 stay; only the payload and its matching live-control
  mirror are rolled back.
- **The Star Wars Outlaws profile now matches what the device diagnosis
  proved.** `Outlaws.exe` gets `Menu.OverlayMenu=false` (the Vulkan overlay
  crashed at `MenuOverlayVk::CreateSwapchain`), `Plugins.LoadAsiPlugins=false`
  and no live ASI installed (the ASI is another crashing hook), and FSR 3.1
  instead of FSR 4 Lite (`UpscalerIndex=1`, `Fsr4GpuSupport=0`, `Fsr4Model=0`,
  watermark off). XeSS input stays on; FSR 3.1/FidelityFX input hooks,
  spoofing, fakenvapi and the Agility SDK upgrade stay off. Set the game's
  upscaler to **XeSS**.

### Changed

- **A start-up repair no longer resets the user's upscaler choice.** It still
  re-applies the crash-safety keys (overlay, ASI loading, input hooks,
  spoofing), so choosing FSR 4 manually in the UI survives a plugin restart;
  the FSR 3.1 default is written once at install.
- **The live-control ASI and generated schema/headers match `1e568bb3` again.**
  Live control is deliberately unavailable for Outlaws because its profile
  skips the ASI; every other game keeps it. Reinstall OptiScaler for games set
  up by 0.0.30/0.0.31 so the reverted payload is copied into the game folder.

## [0.0.31] - 2026-12-05

### Fixed

- **Star Wars Outlaws no longer crashes a few seconds after launch.** On AMD,
  OptiScaler's defaults hook the game's FSR 3.1/FidelityFX inputs, and Outlaws
  crashes while that hook is being set up. A new per-executable compatibility
  profile for `Outlaws.exe` turns FSR 3.1 and FidelityFX input hooking off,
  turns XeSS input on, and leaves Streamline/DXGI spoofing, fakenvapi and the
  Agility SDK upgrade off. FSR 4 output stays selected, so the game still gets
  FSR 4 Lite — fed by its own XeSS input instead of the crashing one. Set the
  game's upscaler to **XeSS**; OptiScaler turns that input into FSR 4.
- **Installs made by an older release are repaired when the plugin starts**, so
  updating is enough; the game does not have to be uninstalled and reinstalled.

### Changed

- **Compatibility profiles are a general mechanism keyed by the game's
  executable**, not a path special case. The profile is written at install
  time and re-applied over wiki settings, so a later plan cannot put a crashing
  hook back.

## [0.0.30] - 2026-12-05

### Fixed

- **Launcher shortcuts resolve to the game, not to `Program Files`.** A
  Ubisoft shortcut from a real Deck targets `upc.exe`, which was not in the
  launcher table; it fell through to the generic prefix scan and installed
  OptiScaler into `Program Files/Internet Explorer`, next to `iexplore.exe`.
  `upc.exe`, the other Ubisoft binaries, EA, Battle.net, Amazon, GOG and
  Heroic clients are now all recognised.
- **Launch URI schemes map explicitly to their store.** `uplay://` → Ubisoft,
  `origin://`/`origin2://` → EA, `bnet://` → Battle.net,
  `com.epicgames.launcher://` → Epic, `amazon-games://` → Amazon, `gog://` →
  GOG and `heroic://` → Heroic. An unknown scheme is no longer treated as
  "generic" and never triggers a prefix scan.
- **Each store's own install record is used where it exists.** Ubisoft's
  `system.reg` `Installs/<id>/InstallDir`, EA's registry and `EA Desktop`
  data, Battle.net's `Battle.net.config` and registry, Heroic's
  `GamesConfig/<appid>.json` and `store_cache`, and GOG's registry plus
  `goggame-*.info` all resolve the exact game folder; a store's games root is
  only accepted when it holds exactly one game.
- **Shared and system folders are never install targets.** `Program Files`,
  `Program Files (x86)`, `drive_c`, `ProgramData`, `Windows` and a store's
  own directory are refused, and launcher/system executables (`iexplore.exe`,
  `explorer.exe`, `upc.exe`, `EADesktop.exe`, `Battle.net.exe`,
  `UbisoftConnect.exe`, `Galaxy.exe`, …) are blacklisted as render targets.

### Changed

- **Bundled OptiScaler updated to the 2026-12-04 nightly** (still
  `v10.0.0-pre1`, commit `9e0e8b71`): the new `D3D12_OptiScaler/D3D12Core.dll`
  and root `OptiScaler.dll` are carried, and the live-control mirror is
  rebuilt against the nightly's `Config` layout.
- **FSR 4 4.1.1 Lite builds are pinned alongside 4.1.1b** — both the Lossy
  and Exact INT8 Lite variants, with archive and DLL hashes, for Deck users
  who want the smaller model.
- **Schema follows the new reference INI**: flip-meter settings, overlay
  hide flags, BaBa/OptiSharpen and the new FSR 4 defaults are all generated
  from the shipped ini, including multi-line choice lists such as
  `FpsOverlayType` 0–7.

## [0.0.29] - 2026-11-16

### Fixed

- **Polish now shows up whatever registry.vdf says.** The webview locale
  (which tracks the Steam client language on SteamOS) picks the UI
  language first, and the registry.vdf/localconfig.vdf lookup backs it
  up: the exact HKCU path stays, and a walk for the Valve/Steam language
  node - wherever the client nested it - handles Steam node layouts the
  exact path does not know. The two signals agree everywhere they meet,
  and anything that is not Polish from either stays English.

## [0.0.28] - 2026-11-16

### Added

- **The UI now speaks Polish as well as English, following the language the
  Steam client runs in.** The backend reads the language from Steam's
  registry.vdf (HKCU/Software/Valve/Steam), falls back to the newest
  account's localconfig.vdf, and then to English; the frontend re-renders
  the moment it arrives. Every panel, prompt and status line is translated
  - around 650 strings, with Polish plural forms wherever a count changes
  the wording.

### Changed

- **Bundled OptiScaler updated to the 2026-11-16 nightly** (still
  10.0.0-pre1, built from 1e568bb3): `DisableHudless` moves to `[FrameGen]`
  as `FGDisableHudless` - the legacy key is only read when FGInput is
  NvngxFG and is never saved - and DLSSG detection becomes time-expiring,
  so a game stuck below 2 FPS now reads as frame generation off.
- **The live-control State mirror follows the nightly's new layout.** The
  expiring DLSSG count and the new PresentRateMeter beside it add 208 bytes
  before the frame-interval pair, so every tail offset moved; the ASI is
  rebuilt against the new layout and its static_asserts pin it. Run
  **Reinstall live control** once after this update.
- **Build dependencies refreshed** (decky/ui 4.16.5, jsdom 31, rollup
  4.68, tslib 2.9, @types/react 19.3).

## [0.0.27] - 2026-11-13

### Changed

- **Bundled OptiScaler updated to the 2026-11-13 nightly** (still
  10.0.0-pre1, built from 5f69a25d): FidelityFX SDK stays at 4.1.2, so the
  bundled FSR files are unchanged. Upstream adds custom upscaler providers
  for DX11 (`CustomUpscalerDx11`), DLSS-D ray-reconstruction support
  (`CustomRRUpscaler`, with the handle set OptiScaler now keeps in State),
  an AMD driver flip meter (RDNA 4 only), Vulkan present-mode tracking,
  FSR-FG provider selection (`FSRFG.Provider`), and XeFG/DLSSG/Vulkan FG
  crash fixes.
- **The live-control State mirror follows the nightly's new layout.** The
  flip-meter support optional moved the frame counter 8 bytes further in
  front of the backend map, capturedHudlesses is now paired with a mutex,
  and the ray-reconstruction set plus the Vulkan present-mode run sit
  between the upscaler enum and the FFX version lists, moving the
  frame-interval pair 80 bytes deeper. Every offset is compiler-asserted
  and the table disambiguation covers the new set, so live control keeps
  working -- run **Reinstall live control** once after this update.

## [0.0.26] - 2026-11-04

### Fixed

- **The frame-interval pair is read where the game actually keeps it.** The
  State mirror modelled MSVC's deque and the bools around it too wide, so the
  declared pair sat 88 bytes away from the real one and the plugin went
  hunting for a pair in whatever looked plausible nearby -- which is how a
  present call's duration once passed for half the pair and a session
  running at 80 fps was reported at 2643. The layout now matches the
  shipped nightly, so both frame rates are read directly and the search is
  the fallback it was meant to be.

### Added

- **"XeSS FG (game's own)" method** for games that ship XeSS frame
  generation of their own (Medieval Dynasty in DX12, for one): the game's
  own FG path feeds the generator, which sidesteps the depth and
  motion-vector hunt the upscaler input depends on.

## [0.0.25] - 2026-11-04

### Fixed

- **The "with fg" frame rate is no longer scaled by a non-interval.** The
  in-game plugin searches State for the two frame-interval doubles, and the
  field right above the pair -- the duration of one FG present call, a
  sub-millisecond number remeasured every frame -- once passed for an
  interval: a session running at 80 fps read "2643 with fg". The duration
  is excluded from the search now, the declared pair is preferred, and the
  backend refuses to scale by any ratio no frame generator can produce.

### Changed

- **Arming and activation are separate controls.** The Method dropdown no
  longer requires the frame-generation toggle to be on first: it picks the
  input/output pair the game reads once at launch, while the toggle only
  switches the generator on and off -- live, once the session is armed.
- **The "In game" line says what is missing instead of a bare rate.** When
  nothing is being generated it reads "restart required" right after the
  method changes, and "armed, but this session generates no frames" when
  the session is up and the generator still produces nothing.

## [0.0.24] - 2026-11-04

### Fixed

- **The frame-generation toggle now mirrors the overlay's hotkey exactly.**
  The hotkey writes FGEnabled and raises State's fgChanged flag when it turns
  frame generation on, so OptiScaler rebuilds the generator's context on the
  next frame; the panel's toggle sent only the config write. The toggle now
  sends the same raise, best effort -- OptiScaler's per-frame activation
  covers the enable either way, so a missing flag no longer reads as a
  broken toggle.

## [0.0.23] - 2026-11-04

### Fixed

- **Frame generation armed a route most games cannot feed.** Turning the
  frame-generation toggle on with no method chosen wrote FGInput "fsrfg",
  the input for games that already call FidelityFX frame generation
  themselves -- in a game that never does, frame generation came up
  "enabled" doing nothing: same frame rate, no FSR-FG watermark. The
  default is now the Upscaler input, which takes its motion vectors from
  OptiScaler's own upscaler and needs nothing from the game.
- **"FSR3-FG via Nukem's" wrote an input OptiScaler does not have.** The
  preset wrote FGInput "nukems"; the documented route is FGInput "nvngxfg"
  with the Nukems replacement, which is what the preset writes now.
- **Arming frame generation mid-session looked like it worked.** The input
  and output are read once, when the game starts. Turning frame generation
  on in a game that is already running now says so with the restart notice
  instead of leaving the toggle looking broken.

### Added

- **"Upscaler (FSR FG)" frame generation method** for games without their
  own frame generation, and a rendered-to-presented reading under the
  in-game status whenever frame generation is actively interpolating.

## [0.0.22] - 2026-11-04

### Fixed

- **Live control could not find the running game's State any more.** v10's
  State stores an eight-byte start time between the game name and the game
  version, and the scan expected those strings unbroken -- so on the bundled
  nightly the frame rate never appeared, the upscaler could not be switched,
  and nothing but the config writes ever landed. The scan now steps over the
  time point, which restores the frame counter, the backend map, the frame
  generation flags and the FidelityFX version lists.
- **Watermark toggles saved but nothing appeared on screen.** The
  closed-source FSR 4 and FSR-FG runtimes read their watermark variables only
  when their context is created, so mirroring the setting into the variables
  changed nothing until the next launch. A watermark change now asks for the
  same rebuild the overlay's own checkbox asks for -- the upscaler feature
  for FSR 4, the frame generator for FSR-FG -- and the rebuild is what makes
  the new value reach the driver.

### Added

- **Watermark toggles on the Basic page.** The two watermark switches no
  longer need the Advanced tab; each appears beside the part of the panel
  that runs it -- the FSR 4 badge under the upscaler, the FSR-FG badge under
  frame generation.

## [0.0.21] - 2026-11-04

### Fixed

- **Copy diagnostics glued its lines together with a broken separator.** The
  button worked, but the clipboard text carried a stray snippet of the build
  tooling between every line -- readable, and still a pain to paste cleanly.
  Lines are now separated with real newlines.
- **The payload cache could keep serving an old OptiScaler build.** The
  extracted copy was keyed to the version tag alone, and nightly builds ship
  under the same tag for weeks -- so "reinstall" could happily copy a stale
  build out of the cache forever. The cache now records the SHA of the
  archive it was extracted from and re-extracts whenever the bundled archive
  changes, including a cache from before this change: no marker, no service.
- **The build-mismatch warning now names the button that fixes it.**
  "Reinstall" was ambiguous on a page with two reinstall buttons; the warning
  now says to reinstall OptiScaler itself in the section at the top of the
  page, not live control.

## [0.0.20] - 2026-11-04

### Added

- **Diagnostics can be copied to the clipboard.** The log lives in a
  scrolling panel, which made "paste it to the developer" a retyping
  exercise; a copy button beside Show diagnostics now puts the whole thing
  on the clipboard, with a fallback for webviews without the async
  clipboard API.
- **The panel now names the build that breaks live control.** OptiScaler's
  own log starts with its version banner, and the live-control plugin
  mirrors the memory layout of exactly one build -- so a game running any
  other OptiScaler loads the plugin but never finds the config object, and
  reads as "not connected" with no hint why. Show diagnostics now compares
  the running build's commit against the one bundled here and says, in
  plain words, that reinstalling OptiScaler from the plugin is the fix.

## [0.0.19] - 2026-11-04

### Added

- **The FSR 4 and FG watermarks can now be toggled live.** The overlay's
  checkboxes work without a restart because the watermarks are drawn by
  closed-source native runtimes that read the MLSR-WATERMARK /
  MLFI-WATERMARK process variables as the game runs; the live-control ASI now
  mirrors the two Config members into those variables every loop, exactly the
  way the overlay does, so the panel's toggles behave like the overlay's own
  instead of waiting for the next launch.

### Changed

- **A failed Config scan now says what it found instead of one flat line.**
  "Not connected" past the discovery window was indistinguishable from a
  plugin that never loaded at all. The scan now reports how far the
  best-matching candidate got -- which check it failed and the value it
  observed there -- plus the OptiScaler module's file and byte size and
  one-time lines when the State and the backend map are located, so a single
  diagnostics paste names the divergence instead of another round of guessing.
  Show diagnostics keeps the head of OptiScaler's log too, where its version
  banner lives.

## [0.0.18] - 2026-11-04

### Fixed

- **A loaded live-control plugin that could not attach read as if it never
  ran.** The in-game ASI writes its status and log beside the ini only once
  it has located OptiScaler's Config in memory; until then it parks them in
  the OptiScaler sub-folder its module sits in, and when discovery failed
  they stayed there for the whole session while the backend read only the
  game folder. The panel reported "not connected" with no log and no error,
  on every game alike. The backend now reads that provisional folder too —
  and treats it as the plugin's own rather than as a mismatch — while the
  ASI's first guess goes up past the OptiScaler folder to the game root
  where the ini lives, and adopting that same folder no longer deletes the
  first log lines. A plugin that loads but cannot attach now says so, with
  its error, instead of staying silent.
- **OptiScaler's own log was never written, so loading could not be
  traced.** v10 ships file logging off by default: without OptiScaler.log
  there is no answer to "did OptiScaler even search the plugins folder",
  and no record of what LoadLibrary answered when it did. Installing live
  control now writes LogToFile, SingleFile and LogLevel (trace) alongside
  LoadAsiPlugins, and Show diagnostics tails OptiScaler's log after the
  plugin's own.

## [0.0.17] - 2026-11-04

### Fixed

- **Games added through Steam's own import resolved to Xodus's shortcuts
  folder.** Xodus adds a game to a running Steam with the .desktop file it
  generates, and Steam keeps the whole launch line -- /bin/sh, the
  launch-game script and the game's id -- in the shortcut's *target*,
  leaving the launch options empty. The resolver read only the launch
  options, found no game there, and fell back to the shortcut's start
  directory: the shortcuts folder itself. OptiScaler was installed into
  it, and live control had no game to wait for. The whole command line
  is searched now, target and launch options as one, so an imported
  Xodus shortcut resolves to the folder its game runs from, and one
  whose game cannot be found refuses to resolve instead of pointing at
  the launcher's own folders. Desktop-imported shortcuts of the other
  launchers read the same joined line.

## [0.0.16] - 2026-11-04

### Fixed

- **Xodus games installed with nothing where it counts.** A Xodus game
  resolved to the folder its state file names — the install root — while
  the state also names the executable the game runs, its folder several
  levels below (Binaries/WinGDK for a package install, whose executable
  is an encrypted blob no folder scan can find). OptiScaler was installed
  into the install root, where nothing loads it. The folder the state's
  executable names is now the one managed, matched case-insensitively
  against the folders on disk; without it the install folder answers,
  as before.
- **Launch views on filesystems that cannot hold them were never found.**
  When the game's own filesystem refuses private permissions or
  symlinks — an SD card, an exFAT or NTFS drive — the backend creates
  the view in the system's temporary directory instead, without the dot
  in the prefix. Those directories are now searched too, and a view
  there is only taken when the game's own files link into it, which is
  what names the folder it mirrors. Live status, commands and live
  control installs all follow the game there.

## [0.0.15] - 2026-11-04

### Fixed

- **Live control stayed "waiting for the game" in Xodus games whose
  executable sits deeper than the game's root.** Xodus materializes its
  launch view next to the game's root folder, so for a game installed at
  `Game/Binaries/Win64` the view lands next to `Game`, and the in-game
  module keeps its control files in the view's copy of `Binaries/Win64`.
  The panel looked for views only next to the folder it manages, so it
  never found the files of exactly those games. Views are now searched
  around every ancestor of the target folder, each followed into the
  folder inside it that mirrors the target, and a view is only taken when
  the game's own files link back into the folder it mirrors — a
  neighbour game's view can no longer be mistaken for this one's.
  Offline-mode views (`.xodus-offline-*`) are recognized too.

### Added

- The Xodus probe lists the folder inside a view that mirrors the game's
  executable folder, next to the files that view carries.

## [0.0.14] - 2026-11-04

### Fixed

- **Live control stayed "not connected" in Xodus games, whatever
  the rebuild fixed.** An encrypted Xodus game starts OptiScaler out of its
  temporary chain view, and the in-game module keeps its status, log and
  command files next to the DLL it was loaded from — the view, which the
  panel never looked in. Those files are now read from and written to every
  folder the game may be running from: the newest status and log win, a
  command reaches all of them, a control directory reported inside a view
  counts as a match, and installing live control drops the module into a
  running view as well, so the current session picks it up without waiting
  for a relaunch. The Xodus probe now also reports whether a view carries
  the live-control module itself.
## [0.0.13] - 2026-11-04

### Fixed

- **Live control said "not connected" and the live watermark never
  appeared.** The ASI backend mirrors OptiScaler's `Config` struct at fixed
  offsets, and those offsets moved: the bundled nightly (2026-11-04) carries
  108 lines of `Config.h` changes the pinned pre-release headers the
  backend was built against did not have — the FPS-overlay presets and
  positions, the flip-metering pair, per-name custom upscaler indexes. Every
  live read then failed validation against the shipped runtime. The headers
  are re-pinned to the nightly's exact commit (5eb4bfab, 2026-11-03), the
  layout generator and the self-test learned the new declarations, and the
  ASI is rebuilt from them. Live control reconnects and the watermark toggle
  works again; reinstall live control in the game to pick up the new ASI.

### Added

- **Xodus Nexus: encrypted games can be diagnosed, not guessed at.** Xodus
  starts encrypted games out of a temporary chain view it materializes next
  to the install and tears down at exit, and its backend scrubs
  `WINEDLLOVERRIDES` inherited from Steam's launch options — only the
  options configured inside Xodus itself reach the game's Wine. The live
  panel therefore has *Check Xodus launch views*: run it while the game is
  running and it reads the view the executable actually started from,
  reporting which of OptiScaler's files the view carries and where they
  link. That is the one honest answer to whether a dxgi.dll will load in an
  encrypted game that the closed backend permits.
## [0.0.12] - 2026-11-04

### Fixed

- **Non-Steam launcher shortcuts stopped starting their game.** Installing
  OptiScaler offers to write a `WINEDLLOVERRIDES` override into Steam's
  launch options. A shortcut whose options are pure arguments — every Xodus
  Nexus game (`/bin/sh`, a `launch-game` script and the game's id, or the
  AppImage with `--launch-game`; a bare `uplay://` URL; any game whose own
  options lack `%command%`) — got the override prepended to the arguments,
  because Steam puts a shortcut's exe in front of its options. Xodus Nexus
  forwards its first argument as the game's id, so it refused to start with
  *Invalid game shortcut ID*. The override now goes in behind `%command%`,
  where Steam writes the exe back: the assignment lands in front of the
  command where the shell reads it, and every argument the shortcut needs
  stays after it, verbatim. Applying the options again repairs a shortcut an
  earlier release broke this way, on install or from the set-up checklist.
- **Options Steam will not report are never replaced for shortcuts.** A
  non-Steam shortcut's options are the command that starts its game; when
  neither the client nor `shortcuts.vdf` can say what is there, writing to
  the field replaces that command with a guess and the game stops starting.
  The write is refused and a toast says so instead.
- **A reinstall no longer stacks a second override**, and merging into
  options that already carry REFramework's `dinput8` folds the two
  `WINEDLLOVERRIDES` assignments into one instead of leaving the shell to
  keep only the last — which silently dropped whichever came first.

### Added

- Unit tests for the launch-options merge, one per launcher shortcut style:
  Xodus Nexus' script and direct-AppImage forms, Epic and uplay URLs, bare
  arguments, REFramework's `dinput8`, reinstalls, and repairs of options an
  earlier release wrote wrong (`vitest run`).

## [0.0.11] - 2026-11-04

### Added

- **Xodus Nexus / Nexus Launcher games.** Xodus is native Linux — an AppImage,
  not a Windows launcher inside a Proton prefix — so its Steam shortcuts are
  ``/bin/sh`` wrappers around a script it generates, with the game named by a
  16-hex id it keeps in its own ``launcher-state.json``. The plugin reads that
  state file and resolves each shortcut to the exact game folder it names, and
  the launcher's own shortcut to the root it installs games into. Encrypted-exe
  games start through a temporary chain view that symlinks back to the install
  folder, so the game folder stays the right target either way.
- Deeper default install roots for Ubisoft Connect, Amazon Games and GOG Galaxy
  prefixes — the games sit one level below the folders the first guess assumed.

### Fixed

- **Epic games silently fell back to the install root.** The path mapping that
  reads Epic's ``.item`` manifests escaped its own backslash twice, so
  ``InstallLocation`` never matched a folder on disk and every Epic shortcut
  resolved to ``Program Files/Epic Games`` instead of the game its URL names.
  The launcher-shortcut selftest added for this release caught it; 0.0.10
  shipped with it.
- A launcher shortcut that resolves to nothing — an unknown Xodus id, an empty
  launcher prefix — now yields no folder at all instead of falling back to the
  launcher's own or ``/bin``, the folders this whole mechanism exists to keep
  OptiScaler out of.

## [0.0.10] - 2026-11-04

### Added

- **Games from NonSteamLaunchers launchers.** Epic, Battle.net, Ubisoft Connect, EA App,
  Amazon Games, GOG Galaxy — a shortcut those launchers add points at the launcher's own EXE
  and only names the game in a URL argument, so the plugin used to install OptiScaler into
  the launcher's folder and its launch-options override wiped the URL that starts the game
  at all. Shortcut resolution now follows the launcher URL and the per-launcher install
  roots inside the Proton prefix, and launch options are merged instead of replaced, so the
  shortcut keeps everything it needs to start its game.
- CI fetches the pinned OptiScaler runtime itself. Both workflows download the exact archive
  the constants pin and verify its SHA-256, so the build is self-tested against the payload
  the release zip will actually carry.

### Changed

- Bundled runtime refreshed to the **nightly 2026-11-04** build of OptiScaler 10.0.0-pre1.
  Its FidelityFX backend bundles the SDK 4.1.2 upscalers with the FSR 4 and FSR 4 INT8-Lite
  models, so FSR 4 needs no extra download on any GPU. Note: the live-control ASI was built
  against the October pre1 and validates every offset before it writes, so if the nightly
  moved them the panel falls back to *next launch* settings rather than live ones.

### Fixed

- **Live control never attached on v10.** v10 moved the OptiScaler libraries
  into `<game>/OptiScaler/`, so the bundled ASI — which sits in
  `OptiScaler/plugins/` — was deriving its folder by stepping up one level and
  landing in `OptiScaler/`, while the panel reads and writes the control files
  in the game folder where `OptiScaler.ini` lives. The ASI now reads the ini's
  absolute path from OptiScaler's own `Config` and writes there, removing the
  provisional status file it had already left in the wrong folder.

- **Reinstall no longer clobbers a selected FSR 4 community build, and
  uninstall no longer restores our own libraries as the game's.** The payload
  copies the `OptiScaler/` directory wholesale, after the file loop had already
  skipped the community upscaler it holds — so a reinstall silently restored
  the bundled FSR 4 library over it. And the directory backup was taken only
  after the files loop had placed our libraries inside `OptiScaler/`, so an
  uninstall could put them back as if the game shipped them. Directory backups
  are now taken before anything is placed, and the directory copy preserves
  the selected build's upscaler the same way the file copy does. The FSR 4
  lifecycle test these paths had never run on the v10 branch is green again,
  and the live-controls harness — which still asserted the pre-v10 ini keys
  (`Fsr4Update`, `Fsr4ForceEnableInt8`, the `fsr31` backend) — is ported to
  the v10 ones.

## [0.0.9] - 2026-10-21

FSR 4 Lite on the Steam Deck, on OptiScaler v10.

### Changed

- Bundled runtime upgraded to **OptiScaler 10.0.0-pre1** (324 settings across
  37 sections). v10 renamed the DX12 FidelityFX backend from `fsr31` to `ffx`
  (`ffx_12` for the DX11/Vulkan interop variants), moved the libraries into
  `<game>/OptiScaler/`, and dropped `fakenvapi` and `amd_fidelityfx_dx12.dll`.
- **FSR 4 — Steam Deck** is now **FSR 4 Lite — Steam Deck**, and needs no
  download. The payload ships AMD's driver FSR libraries `amdxcffx64.dll` and
  `amdvkffx64.dll`, and install writes `Fsr4GpuSupport=4` (INT8) and
  `Fsr4Model=3` (INT8 Lite, the model meant for APUs), with
  `Dx12Upscaler=ffx`, `Dx11Upscaler=ffx_12`, `VulkanUpscaler=ffx_12`,
  `UpscalerIndex=0`. See [Steam Deck FSR 4](docs/steam-deck-fsr4.md).
- `Fsr4Update` and `Fsr4ForceEnableInt8` are gone from v10; the Basic panel and
  the compatibility-list planner now speak `Fsr4GpuSupport` / `Fsr4Model`.
- **Live control is back.** The bundled ASI was rebuilt from `asi/` against the
  v10 headers, so the Quick Access panel can again change frame generation, the
  FidelityFX FG version, the upscaler and the FSR 4 model while the game runs.
  The ASI mirrors v10's `Config` and `State` — including the two per-API FFX
  upscaler lists and the FSR 4 enums — and validates every offset before writing.

### Fixed

- **Upgrading from 0.9.4 left the old layout behind.** Install now removes the
  stale root-level upscalers, `fakenvapi.*`, `D3D12_Optiscaler/` and the old
  live ASI, restoring any displaced game file instead of deleting it. The game's
  `OptiScaler.ini`, REFramework, PDPerfPlugin and launch record are kept.
- A folder the installer had just created for the new layout was being stashed
  as if it were the game's own, which made uninstall leave it behind.
- **The live-option map filed four settings under the wrong member.** The
  generator that builds it read the key-to-member pairing out of `Reload()`,
  where an option read into a local sits next to an unrelated member; it now
  takes the pairing from `Save()`, which states it outright, so
  `Fsr4GpuSupport`, `OutputScaling.Downscaler` and the two `fakenvapi` latency
  options address the fields they name.

## [0.0.7] - 2026-09-18

FSR 4 on the Steam Deck, and the compatibility list is whole again.

### Added

- **FSR 4.1.1b — Steam Deck**, in the Basic upscaler dropdown. One choice
  downloads the community RDNA 2 build of the FidelityFX upscaler, checks it
  against a hash pinned in the plugin, puts it next to the game and switches on
  the INT8 override that reaches FSR 4 on RDNA 2. Close the game first; it
  applies on the next launch. Frame generation is left exactly as it was.
  Thanks to [@drewboardman](https://github.com/drewboardman), who built this and
  tested it on a Deck.
- Setup names which upscaler build is in the game folder, identified by its bytes
  rather than its version — the community build reports the same 4.1.1 the
  released SDK does — and will put the bundled one back.

### Fixed

- **297 of the 695 games on the compatibility list were answering "no wiki entry
  matched".** One row on the wiki was saved without its leading `|`, which the
  parser read as the end of the table, so everything after Metro Exodus was
  invisible: Monster Hunter Wilds, the Resident Evil entries, Stalker 2, The
  Witcher 3 and 293 others. A row that lost its first character is now read as
  the row it is. Bundled list regenerated — 698 entries.
- Games listed under *Upscaler mods support* and *Luma Unreal Engine* no longer
  claim OptiPatcher support they do not have, and their notes are their notes
  rather than the images column. Those two tables have one column fewer than the
  main one, and were being read as though they did not.
- The refreshed list adds Onimusha: Way of the Sword to the games that need
  REFramework in place before OptiScaler can do anything.
- All six FSR 4 quality presets are offered. The reference INI writes them as one
  comma-separated line, of which two were being read, so Quality, Performance,
  DRS and Ultra Performance were rejected by the settings writer and never
  reached the file.
- Choosing an FSR version on RDNA 2 no longer turns on the FSR 4 upgrade path.
  That path forces the FP8 model, which such a GPU does not have, and OptiScaler
  answers with a silent FSR 3 fallback.
- Verification recognises a community upscaler by hash, and reinstalling keeps it
  instead of overwriting it with the bundled build.
- Replacing the upscaler is atomic and rolls back the DLL, the INI and the
  manifest together if any part of it fails. It refuses while the game is
  running, and on an install this plugin did not make.

[0.0.7]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.7

## [0.0.6] - 2026-08-28

Everything from the `0.0.5.x-testing` prereleases, as one release.

### Added

- Non-Steam games can be set up. Their folder is taken from the shortcut's
  target, since Steam reports no install folder for them.
- Games whose wiki entry requires
  [REFramework](https://github.com/praydog/REFramework) say so on the setup
  checklist and link the right build. Installing it for you is disabled for
  now, until I can gather more information to get it fully working.

### Fixed

- A non-Steam game's launch options are read from `shortcuts.vdf`, so removing
  OptiScaler no longer wipes them.
- Settings are read only from the install method this plugin actually performs.
  Monster Hunter Wilds would not boot because of this.
- Settings hedged by an "if", a "try", an "e.g." or a "desired" are reported
  rather than applied. Resident Evil 2 was getting 2× output scaling it never
  asked for.
- Setup names the OptiScaler overlay's new shortcut key when an entry moves it
  off Insert.
- Wiki pages with brackets in the name download again — Resident Evil, Dead
  Space (2023) and Elden Ring were affected. Bundled list regenerated.

[0.0.6]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.6

## [0.0.5.3-testing] - 2026-08-27

Prerelease on the `testing` branch.

### Added

- Non-Steam games can be set up. Their folder is taken from the shortcut's
  target, since Steam reports no install folder for them.

### Changed

- Automatic REFramework setup is disabled for now, until I can gather more
  information to get it fully working. The games that need it still say so and
  link the right build, and REFramework installed by 0.0.5.1/0.0.5.2-testing can
  still be removed.

### Fixed

- A non-Steam game's launch options are read from `shortcuts.vdf`, so removing
  OptiScaler no longer wipes them.

## [0.0.5.2-testing] - 2026-08-24

Prerelease.

### Fixed

- Monster Hunter Wilds would not boot: settings were being read from install
  methods other than the one performed.
- Resident Evil 2 got 2× output scaling it never asked for. Settings hedged by
  an "if", a "try", an "e.g." or a "desired" are reported, not applied.
- Setup names the OptiScaler overlay's new shortcut key when an entry moves it
  off Insert.

## [0.0.5.1-testing] - 2026-08-24

Prerelease. REFramework auto-install — **disabled in 0.0.5.3-testing**.

### Added

- The nine compatibility-list games that need REFramework are detected, and the
  build, the `dinput8` override and `PDPerfPlugin.dll` are stated on the
  checklist.

### Fixed

- Wiki pages with brackets in the name download again — Resident Evil, Dead
  Space (2023) and Elden Ring were affected. Bundled list regenerated.

## [0.0.5] - 2026-08-23

### Added

- Removing OptiScaler asks what to do with the Steam launch options: restore
  what was there, remove only the OptiScaler override, or change nothing. The
  answer can be remembered.
- A Settings tab on the main page: remembered answers, the switch that stops
  answers being kept, and the state of the compatibility list.
- A copy of the compatibility list ships with the plugin, so an offline Deck
  still matches games.

### Changed

- The compatibility list is read from cache and refreshed in the background,
  instead of a network timeout in front of every question.

### Fixed

- Launch options are read from three sources, not just
  `SteamClient.Apps.GetAppLaunchOptions`, which some client builds do not have.
- A wiki that will not download is no longer reported as "your game is not on
  the list", and there is a **Try again** button.
- A stalled connection is retried over IPv4.
- The last-resort unverified TLS context no longer reads the system trust store.

[0.0.5]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.5

## [0.0.4] - 2026-08-21

### Added

- The exact FSR version the running game built, rather than just the backend id.
- A second dropdown for which FSR version to run. Applies without a restart.
- Both frame rates while frame generation is on: what the game renders and what
  reaches the screen.
- A live-control readout that says why a number is missing, and a warning when a
  game's in-game plugin is out of date.

### Fixed

- A dropdown could keep a name its option list no longer used.
- Asking for FSR 4 could silently give you FSR 3.
- A game on the SD card reported itself as "writing to a different folder".
- The newest FSR version was named after the reference INI's build, not the
  bundled one.

[0.0.4]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.4

## [0.0.3] - 2026-08-20

### Fixed

- The upscaler dropdown lagged one change behind after reopening the panel.
- The FidelityFX FG version control disappeared on games reporting one
  generator.

[0.0.3]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.3

## [0.0.2] - 2026-08-20

### Fixed

- A control could display a value it was not set to.
- Picking the third FidelityFX frame generator did nothing.
- Settings the config writer refused are reported instead of left on screen.
- Re-reading the config could undo an edit or blank the panel.
- The live upscaler switch works for DX11 games.

[0.0.2]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.2

## [0.0.1] - 2026-08-20

First public release.

### Added

- Per-game install, into a folder scored automatically and overridable by hand.
  Steam libraries including the SD card, plus any folder as a custom library.
- Automatic setup from the OptiScaler
  [Compatibility List](https://github.com/optiscaler/OptiScaler/wiki/Compatibility-List),
  as a checklist that names the wiki field behind every line before writing it.
- Basic settings (four controls) and Advanced (all 288 options across 34
  sections), generated from the shipped `OptiScaler.ini` and preserving its
  comments.
- Live in-game control of frame generation, the FidelityFX FG version and the
  upscaler, with a frame rate readout, via a bundled ASI plugin.
- Quick Access panel: the running game's live controls and a filtered game list.
- Files an install would overwrite are backed up and restored on uninstall.
- `OptiScaler.log` parsing, bundled
  [OptiPatcher](https://github.com/optiscaler/OptiPatcher), and an **OptiScaler
  Settings** entry in the Steam library context menu.

[0.0.1]: https://github.com/danielcamilo1/decky-optiscaler/releases/tag/v0.0.1
