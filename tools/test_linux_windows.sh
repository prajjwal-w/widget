#!/bin/bash
# Clicks through the widget on pretend Linux desktops: minimize, bring back, reopen, drag, resize, the top bar icon, close.
#   tools/test_linux_windows.sh                    all of them, at the same time
#   tools/test_linux_windows.sh ubuntu openbox     only these
# Nothing appears on your own screen. Needs these, on Ubuntu or Debian:
#   sudo apt install python3-tk xvfb xdotool wmctrl x11-utils mutter openbox xfwm4 metacity
# PYTHON=/path/to/python tests with another Python, such as uv's, whose tkinter has only one old font.
here=$(cd "$(dirname "$0")" && pwd); python=${PYTHON:-python3}

desktop() { case $1 in
  ubuntu)     echo "mutter --headless --wayland --virtual-monitor 1280x800 --sm-disable" ;;   # Ubuntu's usual way
  ubuntu-x11) echo "mutter --x11 --sm-disable" ;;
  xfce)       echo "xfwm4" ;;
  openbox)    echo "openbox" ;;
  metacity)   echo "metacity --sm-disable" ;;
esac; }

if [ "$1" = --click ]; then            # inside a desktop: the test itself
  name=$2 bad=0
  export AGENT_DOCK_DEMO=$TMP/demo AGENT_DOCK_DRAWS=$TMP/draws
  start() { "$python" -B "$here/demo.py" 2>>"$TMP/errors" & }
  window() { wmctrl -l 2>/dev/null | awk '/Agent Dock/{print $1; exit}'; }
  look() { id=$(window); eval "$(xdotool getwindowgeometry --shell "$id" 2>/dev/null)"
           state=$(xprop -id "$id" WM_STATE 2>/dev/null | grep -o 'Normal\|Iconic'); }
  expect() { if [ "$2" = "$3" ]; then echo "ok    $name: $1"; else echo "FAIL  $name: $1 (expected $2, got ${3:-nothing})"; bad=1; fi; }
  click() { xdotool mousemove $((X + WIDTH * $1 / 248)) $((Y + WIDTH * 21 / 248)); sleep .4; xdotool click 1; sleep 1; look; }
  pull() { xdotool mousemove "$1" "$2"; sleep .4; xdotool mousedown 1
           for _ in 1 2 3 4 5; do xdotool mousemove_relative 16 16; sleep .05; done; xdotool mouseup 1; sleep .5; look; }
  draws() { a=$(cat "$TMP/draws"); sleep 3; [ "$a" != "$(cat "$TMP/draws")" ] && echo yes; }

  signed_up() { for _ in $(seq 40); do sleep .5; [ -s "$TMP/icon" ] && break; done; sleep 2; }
  settle() { for _ in $(seq 40); do sleep .5; look; [ "$WIDTH" -gt "$1" ] && break; done; sleep 4; look; }   # a new size takes a while when all desktops run at once

  start; first=$!; for _ in $(seq 20); do sleep .5; [ -n "$(window)" ] && break; done; sleep 2; look
  if [ -z "$id" ]; then echo "FAIL  $name: the desktop has no Agent Dock window: it did not open, or the desktop does not manage it"; cat "$TMP/errors"; exit 1; fi
  click 216;                       expect "minimize" Iconic "$state"
  wmctrl -i -a "$id"; sleep 1; look; expect "back from the taskbar or dock" Normal "$state"
  expect "still updating" yes "$(draws)"
  click 216;                       expect "minimize again" Iconic "$state"
  start; second=$!; sleep 4; look; expect "opening it again brings it back" Normal "$state"
  expect "only one copy" no "$(kill -0 $second 2>/dev/null && echo yes || echo no)"
  x=$X y=$Y;  pull $((X + WIDTH / 2)) $((Y + WIDTH / 2)); expect "drag to move" "80,80" "$((X - x)),$((Y - y))"
  wide=$WIDTH; pull $((X + WIDTH - 5)) $((Y + HEIGHT - 5)); settle "$wide"; expect "drag the corner to grow" yes "$([ "$WIDTH" -gt "$wide" ] && echo yes)"

  # now with a top bar that shows icons, as Ubuntu's does
  "$python" -B "$here/pretend_tray.py" >"$TMP/icon" 2>>"$TMP/errors" & bar=$!
  signed_up
  expect "the icon is in the top bar" yes "$([ -s "$TMP/icon" ] && echo yes)"
  pick() { dbus-send --session --type=method_call --dest="$(tail -1 "$TMP/icon")" /StatusNotifierItem com.canonical.dbusmenu.Event \
             int32:$1 string:clicked variant:int32:0 uint32:0; sleep 1.5; look; }
  shown() { [ -n "$(window)" ] && echo yes || echo no; }
  x=$X y=$Y; click 216;            expect "minimize to the top bar" no "$(shown)"
  pick 2;                          expect "back from the top bar, same place" "Normal $x $y" "$state $X $Y"
  expect "updating again" yes "$(draws)"
  click 235;                       expect "close to the top bar" "no, running" "$(shown), $(kill -0 $first 2>/dev/null && echo running)"
  start; second=$!; sleep 4; look; expect "opening it again shows it" yes "$(shown)"
  kill $bar; sleep 1; click 235;   expect "close without a top bar quits" no "$(kill -0 $first 2>/dev/null && echo yes || echo no)"
  "$python" -B "$here/pretend_tray.py" >"$TMP/icon" 2>>"$TMP/errors" & bar=$!; sleep 1; start; third=$!; signed_up
  pick 3;                          expect "quit from the top bar" no "$(kill -0 $third 2>/dev/null && echo yes || echo no)"
  kill $first $second $third $bar 2>/dev/null; [ -s "$TMP/errors" ] && { echo "FAIL  $name: errors"; cat "$TMP/errors"; bad=1; }
  exit $bad
fi

for tool in xvfb-run xdotool wmctrl xprop dbus-run-session; do
  command -v $tool >/dev/null || { echo "Missing: $tool. Install with:"; sed -n 's/^#   \(sudo apt.*\)/  \1/p' "$0"; exit 2; }
done
"$python" -c 'import tkinter' 2>/dev/null || { echo "$python has no tkinter: sudo apt install python3-tk"; exit 2; }

one() {
  name=$1; run=$(desktop "$name")
  [ -n "$run" ] || { echo "FAIL  no desktop called $name"; return 1; }
  command -v "${run%% *}" >/dev/null || { echo "skip  $name: ${run%% *} is not installed"; return 0; }
  export TMP=$(mktemp -d) LIBGL_ALWAYS_SOFTWARE=1 PYTHON=$python; export XDG_RUNTIME_DIR=$TMP; unset WAYLAND_DISPLAY DISPLAY
  if [ "$name" = ubuntu ]; then
    timeout 90 dbus-run-session -- $run -- bash -c "bash '$0' --click $name >'$TMP/out' 2>&1; echo \$? >'$TMP/code'" >"$TMP/desktop.log" 2>&1
  else
    timeout 90 xvfb-run -a -s "-screen 0 1280x800x24" dbus-run-session -- bash -c \
      "$run >'$TMP/desktop.log' 2>&1 & for _ in \$(seq 30); do sleep .5; wmctrl -m >/dev/null 2>&1 && break; done; sleep 1; bash '$0' --click $name >'$TMP/out' 2>&1; echo \$? >'$TMP/code'; kill %1" >/dev/null 2>&1
  fi
  cat "$TMP/out" 2>/dev/null; code=$(cat "$TMP/code" 2>/dev/null)
  [ -n "$code" ] || { echo "FAIL  $name: the desktop did not start"; tail -5 "$TMP/desktop.log"; code=1; }
  rm -rf "$TMP"; return "$code"
}

[ $# -gt 0 ] || set -- ubuntu ubuntu-x11 xfce openbox metacity
jobs=(); for name in "$@"; do (one "$name") & jobs+=($!); done
bad=0; for job in "${jobs[@]}"; do wait "$job" || bad=1; done
[ $bad = 0 ] && echo "All good." || echo "Something failed."
exit $bad
