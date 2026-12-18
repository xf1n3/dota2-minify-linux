# Maintainer: xf1n3 <xfinw1@gmail.com>
pkgname=dota2-minify-linux
pkgver=2.0.2
pkgrel=1
pkgdesc="Dota 2 mod patcher and toolkit rebuilt for Arch Linux (GUI + CLI)"
arch=('any')
url="https://github.com/xf1n3/dota2-minify-linux"
license=('GPL-3.0-or-later')
depends=(
  'python'
  'python-defusedxml'
  'python-psutil'
  'python-requests'
  'python-typer'
  'python-vdf'
  'python-pywebview'
  'python-gobject'
  'python-cairo'
  'webkit2gtk-4.1'
  'gtk3'
  'ripgrep'
  'xdg-utils'
)
optdepends=(
  'wine: run resourcecompiler for HUD, CSS and XML mods'
  'ffmpeg: convert custom background videos to WebM'
  'imagemagick: convert custom background images to PNG'
  'zenity: native file picker fallback when using --host'
  'chromium: app window for --host mode'
)
makedepends=('git' 'python-build' 'python-installer' 'python-hatchling')
checkdepends=('python-pytest' 'ripgrep')
source=("$pkgname::git+$url.git#tag=v$pkgver")
sha256sums=('SKIP')

build() {
  cd "$srcdir/$pkgname"
  python -m build --wheel --no-isolation --outdir dist .
}

check() {
  cd "$srcdir/$pkgname"
  python -m pytest -q
}

package() {
  cd "$srcdir/$pkgname"
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm644 packaging/dota2-minify-linux.desktop "$pkgdir/usr/share/applications/dota2-minify-linux.desktop"
  install -Dm644 packaging/dota2-minify-linux.png "$pkgdir/usr/share/icons/hicolor/512x512/apps/dota2-minify-linux.png"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
