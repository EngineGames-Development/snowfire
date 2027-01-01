#!/bin/sh
# Installs snowfire for the current user, without sudo:
#   curl -fsSL https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.sh | sh
# Run it again to update. As root it installs to /usr/local/bin.
set -eu

main() {
  url=https://github.com/EngineGames-Development/snowfire/releases/latest/download/snowfire.py

  if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    echo "snowfire needs Python 3.10 or newer as python3. Install it, then run this again." >&2
    exit 1
  fi

  if [ "$(id -u)" = 0 ]; then dir=/usr/local/bin; else dir=$HOME/.local/bin; fi
  mkdir -p "$dir"
  new=$(mktemp "$dir/.snowfire.XXXXXX")
  trap 'rm -f "$new"' EXIT

  if command -v curl >/dev/null 2>&1; then
    curl -fsSL -o "$new" "$url"
  else
    wget -q -O "$new" "$url"
  fi
  version=$(python3 "$new" --version)
  chmod 755 "$new"
  mv -f "$new" "$dir/snowfire"
  echo "Installed $version in $dir"

  case ":$PATH:" in
    *":$dir:"*) echo "Start it with: snowfire"; return ;;
  esac

  # shellcheck disable=SC2016  # written to the file as is
  line='export PATH="$HOME/.local/bin:$PATH"'
  case "${SHELL:-}" in
    */zsh) rc=${ZDOTDIR:-$HOME}/.zshrc ;;
    */bash) if [ "$(uname)" = Darwin ]; then rc=$HOME/.bash_profile; else rc=$HOME/.bashrc; fi ;;
    */fish) echo "Run once: fish_add_path $dir"; echo "Then start it with: snowfire"; return ;;
    *) rc=$HOME/.profile ;;
  esac
  if [ "$dir" = "$HOME/.local/bin" ] && ! grep -qsF "$line" "$rc"; then
    printf '\n# Added by the snowfire installer\n%s\n' "$line" >> "$rc"
    echo "Added $dir to your PATH in $rc"
  fi
  echo "Open a new terminal, then start it with: snowfire"
}

main
