#!/bin/sh
# Installs Claude widget for this user on Mac or Linux. Run it as the page shows:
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

  if ! python3 -c 'import sys,tkinter; sys.exit(sys.version_info<(3,9))' 2>/dev/null; then
    echo "The widget needs Python 3.9 or newer with tkinter. Add it, then run this command again:"
    if [ "$(uname)" = Darwin ]; then echo "  https://www.python.org/downloads/  or  brew install python-tk"
    else echo "  Ubuntu or Debian: sudo apt install python3-tk"; fi
    exit 1
  fi

  dir=$HOME/claude-widget
  echo "Downloading to $dir"
  mkdir -p "$dir/logos" || exit 1
  get() { curl -fsSL "$site/files/$1" -o "$2" || { echo "The download failed: $1"; exit 1; }; }
  get logos.txt "$dir/logos.txt"
  while read -r l; do [ -z "$l" ] || get "logos/$l.png" "$dir/logos/$l.png"; done < "$dir/logos.txt"
  rm "$dir/logos.txt"
  get claude_widget.txt "$dir/claude_widget.new"
  mv "$dir/claude_widget.new" "$dir/claude_widget.py"

  python3 "$dir/claude_widget.py" --install || exit 1
  nohup python3 "$dir/claude_widget.py" >/dev/null 2>&1 < /dev/null &
  echo "The widget is opening. If an older one is open, close it with x and use the Desktop icon."
}
main "$@"
