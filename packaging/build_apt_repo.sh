#!/bin/sh
# Builds a signed apt repository in site/apt from the .deb files in debs/.
# Needs apt-utils and gpg with the signing key already imported.
set -eu
cd "$(dirname "$0")/.."
mkdir -p site/apt
cp debs/*.deb site/apt/
cp packaging/snowfire.gpg site/
cp docs/silvester.gif packaging/index.html site/
cd site/apt
apt-ftparchive packages . > Packages
gzip -9nk Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin=snowfire \
    -o APT::FTPArchive::Release::Label=snowfire \
    -o APT::FTPArchive::Release::Suite=stable release . > ../Release
mv ../Release Release
gpg --batch --yes --clearsign --digest-algo SHA256 -o InRelease Release
gpg --batch --yes --armor --detach-sign --digest-algo SHA256 -o Release.gpg Release
# The published key must be the one that signed this
gpgv --keyring "$(cd ../.. && pwd)/packaging/snowfire.gpg" InRelease > /dev/null
