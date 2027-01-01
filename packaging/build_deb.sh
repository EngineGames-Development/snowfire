#!/bin/sh
# Builds dist/snowfire_<version>_all.deb. Needs only dpkg-deb, no root.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' snowfire.py)
[ -n "$version" ]
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
install -d -m 755 "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/man/man1" \
    "$root/usr/share/doc/snowfire"
sed '1s|.*|#!/usr/bin/python3|' snowfire.py > "$root/usr/bin/snowfire"
chmod 755 "$root/usr/bin/snowfire"
gzip -9nc packaging/snowfire.1 > "$root/usr/share/man/man1/snowfire.1.gz"
install -m 644 LICENSE "$root/usr/share/doc/snowfire/copyright"
cat > "$root/DEBIAN/control" <<CONTROL
Package: snowfire
Version: $version
Architecture: all
Maintainer: EngineGames-Development <201167267+EngineGames-Development@users.noreply.github.com>
Depends: python3 (>= 3.10)
Section: games
Priority: optional
Homepage: https://github.com/EngineGames-Development/snowfire
Description: snow, fireplace and New Year's fireworks in the terminal
 An ASCII animation in the spirit of asciiquarium. The faster it runs, the
 more happens. An autopilot changes scenes and speed by itself.
CONTROL
mkdir -p dist
dpkg-deb --root-owner-group --build "$root" "dist/snowfire_${version}_all.deb"
