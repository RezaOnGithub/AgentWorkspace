# Screen recording (headless-gui)

Record a window, or a scrolling web page, on the virtual display and encode it well. Verified 2026-12-27 in a cloud
session: 4 vCPU, no GPU, Xvfb at 1280x800, FFmpeg 6.1.1 with libx264, Chrome for Testing 159.
General skill: [SKILL.md](SKILL.md). Tools: the `gui` set of `env-doctor`; a browser from the `web` set for pages.
FFmpeg needs `libx264` (`ffmpeg -encoders | grep 264`); Fedora's `ffmpeg-free` may come without it (not tried).
Pages need the full Chromium, not the headless shell: a Chrome on PATH, or
`PLAYWRIGHT_BROWSERS_PATH=~/.local/share/ms-playwright uvx playwright@1.64.1 install chromium`.

## A window
```bash
S=~/.claude/skills/headless-gui/scripts; R="$PWD/.local/rec"; . $S/env.sh     # env.sh sets DISPLAY for xeyes
$S/display.sh start
xeyes +shape -geometry 640x480+100+80 >/dev/null 2>&1 & APP=$!     # package x11-apps
$S/wait-window.sh '^xeyes$' 10
$S/move-pointer.py 0 150 150                                       # first run of uv: before the recording, not in it
(sleep 1; $S/move-pointer.py 4 700 500 700 120 150 520) &          # action, while...
$S/record.sh $R/eyes.nut '^xeyes$' 6                               # ...this records 6 s, losslessly
kill $APP
$S/video-check.py $R/eyes.nut --sheet $R/eyes.png                  # then Read the PNG
$S/encode.sh $R/eyes.nut $R/eyes.mp4                               # add --444 for sharp coloured edges
```

## A page that scrolls
Run this in the background: a recording takes 6 times as long as it plays, more for a heavy page, and must not be cut off.
```bash
S=~/.claude/skills/headless-gui/scripts; R="$PWD/.local/rec"
python3 -m http.server 8123 --bind 127.0.0.1 --directory site >/dev/null 2>&1 & SRV=$!
$S/record-scroll.py http://localhost:8123/ $R/page.nut             # exits 1 if steps came out badly
kill $SRV
$S/video-check.py $R/page.nut --sheet $R/page.png --strip 14x220+5+100     # a strip that only scrolls
$S/encode.sh $R/page.nut $R/page.mp4
```
The result shows the whole browser window, scrolling at `--speed` pixels a second with a soft start and stop. It is
not a real-time recording: say so when you hand it over.

## Rules
1. **Capture losslessly, encode later.** A good encoder is too slow to run live next to the program.
2. **Look at the content, not only at the numbers.** A recording can have perfect timing and still show a program
   that did nothing. Read the `--sheet` picture and check that what should move does, before saying so.
3. **Do not record two things at once**, or while something else is busy: they take each other's CPU time.
4. **Say what is not real time**, and which file is the compatible one.

## Findings
- **`xdotool mousemove` is not mouse movement for every program.** It warps the pointer (XWarpPointer), which makes no
  XInput2 raw motion event. xeyes listens for those: the pointer moved on screen, the eyes did not. Counted with
  `xinput test-xi2 --root`: 0 events for 4 warps, 4 for 4 XTEST moves. `move-pointer.py` uses XTEST. Clicks and
  `xdotool mousemove_relative` go through XTEST already.
- **FFmpeg rounds capture times to 1/fps** unless told `-enc_time_base demux`. With `-fps_mode passthrough` alone, a
  clean capture showed a 33 ms gap and frames 0.02 ms apart. With both, 600 frames were 16.4 to 17.0 ms apart.
- **4:2:0 is the limit for saturated edges, not the bitrate.** Red gears on black reached 36.6 dB (RGB PSNR). The same
  frames converted to 4:2:0 and back without any codec reach only 37.5 dB; 4:4:4 at the same CRF gave 44.8 dB in a
  slightly smaller file. So give out 4:2:0 for compatibility and 4:4:4 for quality; do not lower the CRF.
- **Tag the colours.** X11 pixels are sRGB. `encode.sh` converts with the BT.709 matrix to limited range and writes
  matrix, primaries, transfer and range into the file.
- **FFmpeg calls a failed grab a success:** when the window closes or reaches over the screen's edge, it stops early and
  exits 0. `-xerror` makes that an error.
- **Even sizes.** Under openbox, a browser window meant to be 1280x800 came out as 1279x799, and libx264 refuses odd
  sizes in 4:2:0. `encode.sh` trims the odd pixel; scaling would blur everything.
- **AV1 was not worth it here:** SVT-AV1 preset 4 made files 13 to 16 % smaller than x264 `veryslow`, at 3 to 5 times
  the encoding time.
- **glxgears draws about 900 frames a second and takes every core.** Start it with `LP_NUM_THREADS=1 nice -n 10`.
- **A browser without a GPU cannot keep 60 fps** on a busy 1280x800 page: about 5 % of the frames came late, seen as
  78 stalls in 17 s. `--disable-gpu` made no real difference; a GPU emulated by SwiftShader
  (`--use-angle=swiftshader`) fell to about 21 fps.
- **Slow motion fixes that, if the page depends on scroll only.** What was tried, on a page with 915 frames at full speed:

  | method | frames that moved by the wrong distance |
  |---|---|
  | real time | 0 to 15 px instead of 8, 78 stalls |
  | 4x slower, continuous scroll | 203, off by 2 px or more: the clocks of browser and capture drift |
  | 4x slower, stepped, one capture per step | 56 stalls and 56 double steps: captured during the change |
  | 6x slower, stepped, three captures, middle one kept | none, but it failed on a heavy page and with a spinner |
  | each step waits until drawn, last capture before the next step kept (`record-scroll.py`) | none, on all three pages |

- **The first paint after `scrollTo()` can be half done:** the page has scrolled, but its scroll-driven animations are
  still at the previous position. The browser samples scroll timelines before it runs `requestAnimationFrame`
  callbacks. So take the last capture of a step, by time. Comparing pictures does not work: "every distinct frame" keeps
  the half-done ones, and "the one that equals its neighbours" finds none if anything on the page moves by itself.
- **CSS scroll-driven animations:** the `animation` shorthand resets `animation-timeline`, so write the timeline after
  it. `position: fixed` elements use `scroll(root)`; elements in the page use `view()`.
- **Browser window hygiene:** drop Playwright's `--enable-automation` and add `--test-type`, or a warning bar sits at
  the top of the recording. Click into the page or blur, or the address bar stays selected.
