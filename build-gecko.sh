#!/bin/bash
# Cross-compile Gecko (xulrunner-qt5 with EmbedLite) for Sailfish OS aarch64 on
# a Linux host, using the Sailfish SDK target rootfs as sysroot.
#
#   GECKO_SRC  sailfishos/gecko-dev checkout (packaging repo with the Firefox
#              tree in gecko-dev/ and the Sailfish patches applied)
#   SYSROOT    exported Sailfish SDK aarch64 target rootfs
#   OBJDIR     build directory
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
top=$(cd "$here/../../.." && pwd)    # firefox-esr checkout holding src/, sysroot
: "${GECKO_SRC:=$top/.claude/worktrees/gecko-dev}"
: "${SYSROOT:=$top/sysroot-aarch64}"
: "${OBJDIR:=$top/obj-aarch64}"
# Everything the RPM installs lives below this private directory.
: "${PKG_LIBDIR:=/usr/lib64/waves}"

target=aarch64-unknown-linux-gnu
gccdir=$(echo "$SYSROOT"/usr/lib64/gcc/aarch64-meego-linux-gnu/*)
srcdir=$GECKO_SRC/gecko-dev
version=$(cat "$srcdir/browser/config/version.txt")
mozappdir=$PKG_LIBDIR/xulrunner-qt5-$version

# Make the SDK's Qt 5.6 headers acceptable to a current clang.
for p in "$here"/sysroot-patches/*.patch; do
    if patch -d "$SYSROOT" -p1 -N --dry-run -s < "$p" >/dev/null 2>&1; then
        patch -d "$SYSROOT" -p1 -N -s < "$p"
    fi
done

mkdir -p "$OBJDIR" "$OBJDIR/bin"
ln -sf "$here/tools/target-moc" "$OBJDIR/bin/moc"
ln -sf "$here/tools/target-moc" "$OBJDIR/bin/target-rcc"
ln -sf "$here/tools/target-moc" "$OBJDIR/bin/rcc"
export PATH="$OBJDIR/bin:$PATH"

# Identity of this embedding, so it does not share paths with the stock
# browser's engine.
cat > "$OBJDIR/waves-config.h" <<CONFIG
#define EMBEDLITE_COMPONENTS_DIR "$PKG_LIBDIR/mozembedlite"
#define EMBEDLITE_USER_SEARCH_DIR ".local/share/fyi.pip/waves/searchEngines"
#define MOZ_EMBED_CACHE_CLEAN_MARKER "/var/lib/_WAVES_CACHE_CLEAN_"
CONFIG

# A compiler cache, so that a topic branch's worktree, which builds in an
# objdir of its own, reuses what other worktrees compiled: sccache leaves the
# source and object directories out of what it compares.
sccache=$(command -v sccache || echo "$HOME/.cargo/bin/sccache")
if [ -x "$sccache" ]; then
    export SCCACHE_BASEDIRS="$GECKO_SRC:$OBJDIR"
else
    sccache=
fi

mozconfig=$OBJDIR/mozconfig
{
    cat "$GECKO_SRC/embedding/embedlite/config/mozconfig.merqtxulrunner" |
        sed -e '/--with-system-nspr/d' -e '/--with-system-nss/d' \
            -e '/MOZ_DEBUG_SYMBOLS/d' -e '/--enable-debug-symbols/d' \
            -e 's|-I/usr/include/freetype2|-I'"$SYSROOT"'/usr/include/freetype2|'
    cat <<EOF

# --- cross build on the host ---
mk_add_options MOZ_OBJDIR=$OBJDIR
ac_add_options --target=$target
ac_add_options --with-sysroot=$SYSROOT
ac_add_options --libdir=$PKG_LIBDIR
ac_add_options --disable-debug-symbols
ac_add_options --disable-strip
ac_add_options --disable-install-strip
ac_add_options --disable-elf-hack
ac_add_options --enable-linker=lld
ac_add_options --with-libclang-path=/usr/lib
${sccache:+ac_add_options --with-ccache=$sccache}

# Libraries the phone has new enough versions of. NSPR, NSS, SQLite and ICU
# are older on Sailfish 5.x than ESR 153 needs, so Gecko bundles its own.
ac_add_options --with-system-jpeg
ac_add_options --with-system-zlib
ac_add_options --with-system-ffi
ac_add_options --with-system-png
ac_add_options --with-system-pixman
ac_add_options --with-system-libvpx
ac_add_options --with-system-webp

export CC="clang --target=$target --gcc-install-dir=$gccdir"
export CXX="clang++ --target=$target --gcc-install-dir=$gccdir"
export HOST_CC=clang
export HOST_CXX=clang++
export AR=llvm-ar
export NM=llvm-nm
export RANLIB=llvm-ranlib
export READELF=llvm-readelf
export OBJCOPY=llvm-objcopy
export CFLAGS="\$CFLAGS -Wno-psabi -Wno-attributes"
export CXXFLAGS="\$CXXFLAGS -Wno-psabi -Wno-attributes -include $OBJDIR/waves-config.h"
export BINDGEN_CFLAGS="--gcc-install-dir=$gccdir"
export LDFLAGS="-Wl,--gc-sections -Wl,-rpath=$mozappdir"
export PKG_CONFIG_SYSROOT_DIR=$SYSROOT
export PKG_CONFIG_LIBDIR=$SYSROOT/usr/lib64/pkgconfig:$SYSROOT/usr/share/pkgconfig
export MOC=$OBJDIR/bin/moc
export RCC=$OBJDIR/bin/rcc
EOF
} > "$mozconfig"

echo "$version" > "$srcdir/config/milestone.txt"

export MOZCONFIG=$mozconfig
export MOZBUILD_STATE_PATH=$top/.mozbuild
export MACH_BUILD_PYTHON_NATIVE_PACKAGE_SOURCE=none
cd "$srcdir"
case "${1:-build}" in
    configure) ./mach configure ;;
    build) ./mach build -j"$(nproc)" && ./mach build faster FASTER_RECURSIVE_MAKE=1 -j"$(nproc)" ;;
    *) ./mach "$@" ;;
esac
