%global gecko_version 153.9.0
%global wavesdir %{_libdir}/waves
%global gredir %{wavesdir}/xulrunner-qt5-%{gecko_version}

# Everything below %%{wavesdir} is private to Waves: never offer its
# libraries to other packages, and never ask the system for them.
%global __provides_exclude_from ^%{wavesdir}/.*$
%global __requires_exclude ^lib(xul|nspr4|plc4|plds4|nss3|nssutil3|smime3|ssl3|softokn3|freebl3|freeblpriv3|mozsqlite3|mozavutil|mozavcodec|gkcodecs|lgpllibs|qt5embedwidget|sailfishwebengine|sailfishbrowser)\\.so.*$
%global debug_package %{nil}
# The engine is cross-built and stripped before packaging.
%global __strip /bin/true

Name:       waves
Version:    %{gecko_version}
Release:    3
Summary:    Web browser with a current Gecko engine
License:    MPL-2.0 AND LGPL-2.1-only AND BSD-3-Clause

BuildRequires:  pkgconfig(Qt5Core)
BuildRequires:  pkgconfig(Qt5Gui)
BuildRequires:  pkgconfig(Qt5Qml)
BuildRequires:  pkgconfig(Qt5Quick)
BuildRequires:  pkgconfig(Qt5DBus)
BuildRequires:  pkgconfig(Qt5Network)
BuildRequires:  pkgconfig(Qt5OpenGL)
BuildRequires:  pkgconfig(Qt5Concurrent)
BuildRequires:  pkgconfig(Qt5Sql)
BuildRequires:  pkgconfig(Qt5Positioning)
BuildRequires:  pkgconfig(pixman-1)
BuildRequires:  pkgconfig(systemsettings)
BuildRequires:  pkgconfig(sailfishsilica)
BuildRequires:  pkgconfig(sailfishpolicy)
BuildRequires:  pkgconfig(mlite5)
BuildRequires:  pkgconfig(nemotransferengine-qt5)
BuildRequires:  pkgconfig(qdeclarative5-boostable)
BuildRequires:  pkgconfig(vault)
BuildRequires:  pkgconfig(dsme_dbus_if)
BuildRequires:  lipstick-qt5-devel
BuildRequires:  qt5-qttools
BuildRequires:  qt5-qttools-linguist
BuildRequires:  autoconf
BuildRequires:  automake
BuildRequires:  libtool
BuildRequires:  rpm-devel

Requires:   mapplauncherd-booster-silica-qt5
Requires:   sailfishsilica-qt5 >= 1.2.33
Requires:   sailfish-components-pickers-qt5 >= 0.1.7
Requires:   declarative-transferengine-qt5 >= 0.3.1
Requires:   nemo-qml-plugin-notifications-qt5 >= 1.0.12
Requires:   nemo-qml-plugin-policy-qt5 >= 0.0.4
Requires:   nemo-qml-plugin-systemsettings >= 0.5.25
Requires:   libqofono-qt5-declarative >= 0.117
Requires:   libkeepalive >= 1.7.0
Requires:   amber-qml-plugin-mpris >= 1.2.10
Requires:   sailfish-policy >= 0.3.31
# CA certificates for the bundled NSS.
Requires:   p11-kit-nss-ckbi
# Builds the packages of web apps added to the app grid.
Requires:   rpm-build-libs

%description
Waves is the Sailfish OS browser with a current Gecko engine (Firefox ESR
%{gecko_version}). It installs next to the stock Sailfish Browser and keeps
its engine, components and profile to itself.

%prep
# Sources are staged by stage.sh: engine/ is the cross-built engine install
# tree, the other directories are the renamed browser frontends.

%build
top=$PWD
E=$top/engine
B=$top/build-tree
inst=$top/inst
mkdir -p "$B/pkgconfig" "$B/sdk"

# Let the frontends build against the staged engine.
ln -sfn "$E%{wavesdir}/xulrunner-qt5-devel-%{gecko_version}/sdk/lib" "$B/sdk/lib"
ln -sfn "$E/usr/include/xulrunner-qt5-%{gecko_version}" "$B/sdk/include"
ln -sfn "$E%{gredir}/libxul.so" "$B/sdk/lib/libxul.so"
for pc in "$E%{wavesdir}"/pkgconfig/*.pc; do
    sed -e "s|^sdkdir=.*|sdkdir=$B/sdk|" \
        -e "s|^includedir=/usr|includedir=$E/usr|" \
        -e 's|^\(Requires:.*mozilla-nspr\) >= *$|\1|' \
        "$pc" > "$B/pkgconfig/${pc##*/}"
done
# Use the engine's own NSPR, not the system one (same soname, older).
cat > "$B/pkgconfig/nspr.pc" <<EOF
Name: NSPR
Description: NSPR bundled with the Waves engine
Version: 4.39
Libs: -L$E%{gredir} -lplds4 -lplc4 -lnspr4
Cflags: -I$E/usr/include/xulrunner-qt5-%{gecko_version}/nspr
EOF

# Make an installed frontend usable by the next one.
fix_pc() {
    for pc in "$inst"/usr/lib64/pkgconfig/*.pc; do
        [ -f "$pc" ] || continue
        sed -i -e "s|^prefix=/usr|prefix=$inst/usr|" \
               -e "s|^libdir=/usr|libdir=$inst/usr|" \
               -e "s|^includedir=/usr|includedir=$inst/usr|" \
               -e "s| -I/usr/include| -I$inst/usr/include|g" "$pc"
        cp "$pc" "$B/pkgconfig/"
    done
}
export PKG_CONFIG_PATH=$B/pkgconfig

# Private libraries and the engine resolve through RPATH (not RUNPATH, so it
# also applies to the libraries' own dependencies).
qmake_args=(
    "QMAKE_LFLAGS+=-Wl,--disable-new-dtags"
    # libxul's own dependencies, for linking executables against it.
    "QMAKE_LFLAGS+=-Wl,-rpath-link,$E%{gredir}"
    "QMAKE_RPATHDIR+=%{wavesdir}/lib"
    "QMAKE_RPATHDIR+=%{gredir}"
    "INCLUDEPATH+=$inst/usr/include"
    "LIBS+=-L$inst/usr/lib64"
)

cd "$top/qtmozembed"
# Where qtmozembed loads the engine from. Written into the project file:
# scratchbox rewrites /usr paths given to qmake on the command line.
sed -i 's|^\( *BIN_DIR=\)\$\$system(pkg-config --variable=runtimedir libxul-embedding)|\1%{gredir}|' src/qmozembed.pri
grep -q '^ *BIN_DIR=%{gredir}$' src/qmozembed.pri
%qmake5 -r VERSION=2.2.0 NO_TESTS=1 "${qmake_args[@]}"
%make_build
make install INSTALL_ROOT="$inst"
fix_pc

cd "$top/embedlite-components"
NO_CONFIGURE=yes ./autogen.sh
./configure --prefix=/usr --libdir=%{wavesdir}
%make_build
make install DESTDIR="$inst"

cd "$top/sailfish-components-webview"
# Only the library and QML modules: no tests, examples or docs.
sed -i 's|^SUBDIRS+=lib import tests examples doc tools$|SUBDIRS+=lib import|' sailfish-components-webview.pro
grep -q '^SUBDIRS+=lib import$' sailfish-components-webview.pro
%qmake5 VERSION=1.8.0 "${qmake_args[@]}"
%make_build
make install INSTALL_ROOT="$inst"
fix_pc

cd "$top/sailfish-browser"
# The browser itself; the jolla-settings page, backup unit and tests are not
# part of Waves.
sed -i 's|^SUBDIRS += apps tests settings backup-unit$|SUBDIRS += apps|' sailfish-browser.pro
grep -q '^SUBDIRS += apps$' sailfish-browser.pro
sed -i 's|^SUBDIRS += lib browser captiveportal$|SUBDIRS += lib browser|' apps/apps.pro
grep -q '^SUBDIRS += lib browser$' apps/apps.pro
%qmake5 -r VERSION=3.1.0 "${qmake_args[@]}"
%make_build
make install INSTALL_ROOT="$inst"

%install
top=$PWD
E=$top/engine
inst=$top/inst
R=%{buildroot}

# Engine runtime.
mkdir -p "$R%{wavesdir}/lib" "$R%{wavesdir}/qml"
cp -a "$E%{gredir}" "$R%{wavesdir}/"
mkdir -p "$R%{gredir}/defaults"
# CA trust from p11-kit, as in the stock engine.
ln -sf %{_libdir}/libnssckbi.so "$R%{gredir}/libnssckbi.so"
ln -sfn %{_datadir}/myspell "$R%{gredir}/dictionaries"

# Frontend libraries and QML modules, private to Waves.
cp -a "$inst"/usr/lib64/lib*.so.* "$R%{wavesdir}/lib/"
cp -a "$inst"/usr/lib64/qt5/qml/Qt5Mozilla "$R%{wavesdir}/qml/"
mkdir -p "$R%{wavesdir}/qml/Sailfish"
cp -a "$inst"/usr/lib64/qt5/qml/Sailfish/WebEngine "$inst"/usr/lib64/qt5/qml/Sailfish/WebView \
    "$R%{wavesdir}/qml/Sailfish/"
cp -a "$inst%{wavesdir}/mozembedlite" "$R%{wavesdir}/"
# The search engines the browser offers, where it and the engine's
# DirProvider look for them: the stock browser's choice, with Ecosia as the
# default.
install -m 644 embedlite-components/search-engines/bing.xml \
    embedlite-components/search-engines/duckduckgo.xml \
    embedlite-components/search-engines/google.xml \
    embedlite-components/search-engines/yahoo.xml \
    embedlite-components/search-engines/list.json \
    data/search-engines/ecosia.xml data/search-engines/qwant.xml \
    "$R%{wavesdir}/mozembedlite/chrome/embedlite/content/"

# The browser.
install -D -m 755 "$inst/usr/bin/sailfish-browser" "$R%{_bindir}/waves"
mkdir -p "$R%{_datadir}/waves"
cp -a "$inst"/usr/share/waves/. "$R%{_datadir}/waves/"
install -D -m 644 data/waves.desktop "$R%{_datadir}/applications/waves.desktop"
for size in 86 108 128 172 256; do
    install -D -m 644 data/icons/${size}x$size/waves.png \
        "$R%{_datadir}/icons/hicolor/${size}x$size/apps/waves.png"
done
install -D -m 644 data/fyi.pip.waves.service "$R%{_datadir}/dbus-1/services/fyi.pip.waves.service"
install -D -m 644 data/fyi.pip.waves.ui.service "$R%{_datadir}/dbus-1/services/fyi.pip.waves.ui.service"
# Starts web apps from the app grid links of earlier versions (see webapp.h).
install -D -m 644 data/fyi.pip.waves.webapps.service "$R%{_datadir}/dbus-1/services/fyi.pip.waves.webapps.service"
# Web app packages put their links to the browser here (see webapppackage.h).
mkdir -p "$R%{_libexecdir}/waves/apps"
install -D -m 644 data/waves.profile "$R%{_sysconfdir}/sailjail/permissions/waves.profile"
# Sandboxed apps are launched through their own booster instance.
install -D -m 644 data/50-waves.conf "$R%{_userunitdir}/user-session.target.d/50-waves.conf"

%post
touch /var/lib/_WAVES_CACHE_CLEAN_ || :
# The sandboxed booster keeps the previous binary loaded, and every browser
# window and web app it starts would run that: start it again.
systemctl-user try-restart booster-silica-qt5@waves.service || :

%postun
if [ "$1" -eq 0 ]; then
    rm -f /var/lib/_WAVES_CACHE_CLEAN_ || :
fi

%files
%{_bindir}/waves
%{wavesdir}
%{_datadir}/waves
%{_datadir}/applications/waves.desktop
%{_datadir}/icons/hicolor/*/apps/waves.png
%{_datadir}/dbus-1/services/fyi.pip.waves.service
%{_datadir}/dbus-1/services/fyi.pip.waves.ui.service
%{_datadir}/dbus-1/services/fyi.pip.waves.webapps.service
%dir %{_libexecdir}/waves
%dir %{_libexecdir}/waves/apps
%config %{_sysconfdir}/sailjail/permissions/waves.profile
%{_userunitdir}/user-session.target.d/50-waves.conf
