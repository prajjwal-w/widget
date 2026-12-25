#!/bin/sh
# Installs Agent Dock for this user on Mac or Linux. Run it as the page shows:
#   curl -fsSL https://<the page>/install.sh | sh -s https://<the page>
main() {
  site=${1%/}
  [ -n "$site" ] || { echo "Copy the whole command from the install page and run it again."; exit 1; }

  # In WSL the widget belongs on the Windows desktop, so Windows installs it.
  if [ -n "$WSL_DISTRO_NAME" ]; then
    echo "Installing on the Windows side."
    cd /mnt/c 2>/dev/null || cd /
    exec powershell.exe -NoProfile -Command "\$u='$site'; irm \"\$u/install.ps1\" | iex" < /dev/tty
  fi

  python=
  for p in python3 /usr/bin/python3 /usr/local/bin/python3; do
    if "$p" -c 'import sys,tkinter; sys.exit(sys.version_info<(3,9))' 2>/dev/null; then python=$p; break; fi
  done
  if [ -z "$python" ]; then
    echo "The widget needs Python 3.9 or newer with tkinter. Add it, then run this command again:"
    if [ "$(uname)" = Darwin ]; then echo "  https://www.python.org/downloads/  or  brew install python-tk"
    else echo "  Ubuntu or Debian: sudo apt install python3-tk"; echo "  Fedora: sudo dnf install python3-tkinter"; echo "  Arch: sudo pacman -S tk"; fi
    exit 1
  fi

  dir=$HOME/agent-dock
  echo "Downloading to $dir"
  mkdir -p "$dir/logos" || exit 1
  get() { curl -fsSL "$site/files/$1" -o "$2" || { echo "The download failed: $1"; exit 1; }; }
  get logos.txt "$dir/logos.txt"
  while read -r l; do [ -z "$l" ] || get "logos/$l.png" "$dir/logos/$l.png"; done < "$dir/logos.txt"
  rm "$dir/logos.txt"
  get dream.txt "$dir/dream.html"
  get agent_dock.txt "$dir/agent_dock.new"
  mv "$dir/agent_dock.new" "$dir/agent_dock.py"

  "$python" "$dir/agent_dock.py" --install || exit 1
  nohup "$python" "$dir/agent_dock.py" >/dev/null 2>&1 < /dev/null &
  echo "The widget is opening. If an older one is open, right-click it, choose Quit and use the Desktop icon."
}
main "$@"
