# Charcoal presentation

Shared presentation owner: android-NDK `38d6899706d855201239d86e1629e2620c0e8821`.
The seven shared resource files are byte-checked against that owner.
The application explicitly uses its fullscreen charcoal theme, independent of
system night mode. Startup windows, framework dialogs and system bars use the
same fixed palette.

Browser panels, controls and labels use the same neutral palette; the neutral GLES canvas and unselected ring surfaces become #212121/#2F2F2F. Path, selected-digit, prime and ghost colors retain their mathematical meaning. The JavaScript arithmetic, SVG geometry, touch interpretation and ring state are unchanged.

`android/link-resources.grease` compiles and links the resource table at the
existing manifest/API boundary. It is invoked by the existing packager through
WITT_GREASE, the absolute canonical Grease entrypoint. The short helper
uses Grease because it sequences Android packaging programs; it adds no
application logic or another source generator. Its parse check is separate
from actual aapt2 execution in CI. No Bash business logic is added.

The existing public test signer, package and version are retained. The maintained builder explicitly supports ARMv7 only; this is not an ARM64/C67 delivery. A new ABI or emulator port is not silently inferred from a successful ARMv7 package.

API29/API34 appearance/state execution and physical C67 acceptance remain
NOT_RUN. Existing host/native compilation and palette-copy checks cannot
establish those results. No installed app or public deployment is changed.

## Host geometry check

Run `python3 tests/witt-sectors.py` with Playwright Chromium installed.
Set `CHROMIUM` to use an existing Chromium executable. The test selects
five different digits at prime five, then changes the third digit alone.
It checks the expected SVG sectors, place labels, nodes and keyboard focus.
It also renders the actual vertex and fragment strings from the Android
source in WebGL 1 and samples inner and outer sectors away from the path.
SVG and GLES use different angular origins and senses. Both count the
digits outward from x0. This check covers the shaders on the host.
The Android input route and installed application still need device tests.
