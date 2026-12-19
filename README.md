# Waves

**A modern Firefox engine as a new browser for Sailfish OS.**

The browser that ships with Sailfish OS runs Gecko 115, the engine of Firefox
ESR 115. Waves brings the current Firefox ESR engine (Gecko 153.9.0) to Jolla
phones as a browser of its own. It installs next to the stock Sailfish
Browser, which keeps working unchanged, and comes as a single RPM.

It is called Waves because it is not Firefox: it is the Sailfish browser
stack on a newer Gecko, with its own name and icon. (You need waves to surf.)

![Waves icon](data/icons/waves.svg)

## Status

Early, but in daily use. Tested on the Jolla Phone (2026) and the Jolla C2,
both on Sailfish OS 5.2.0.22 (aarch64). There are no builds for other
architectures yet.

What works:

- Browsing with Gecko 153.9.0 (Firefox ESR), including pinch zoom
- Logins that survive restarts
- Passkeys and security keys (WebAuthn), including choosing between several
  passkeys for a site (see [Passkeys](#passkeys))
- Web notifications as Sailfish notifications
- **Web apps**: "Add to App Grid" turns a site into an app of its own. Each
  one runs in its own window without browser controls, with its own storage
  and logins, its own icon and name from the site's manifest, and works
  offline where the site supports it. Swipe right to go back.
- Default search engines (Bing, DuckDuckGo, Ecosia, Google, Qwant, Yahoo)
- **Password managers**: logins can be kept in a password manager web app
  instead of the browser (see [Password managers](#password-managers))

Known limitations:

- Web apps run outside the Sailjail sandbox for now; the browser itself is
  sandboxed.
- Jolla's newest browser work (media controls on the lock screen, some
  keyboard fixes) needs engine changes that are not published yet, so Waves
  is based on the browser frontend from just before it.
- Push notifications only arrive while the browser or web app is running.

## Installing

Download the RPM from the [releases](https://github.com/pipobscure/waves/releases)
and install it as root, for example in the Terminal app:

```sh
devel-su pkcon install-local waves-153.9.0-1.aarch64.rpm
```

`pkcon` fetches the few dependencies from the Jolla repositories. Waves
appears in the app grid; the stock browser stays as it is. To make Waves the
browser for links from other apps:

```sh
for t in x-scheme-handler/http x-scheme-handler/https text/html application/xhtml+xml; do
    lca-tool --setmimedefault $t waves
done
```

**Web apps** are installed as small packages of their own, so that the app
grid can delete them like any other app. Adding one shows Sailfish's usual
install confirmation, which needs installing apps from outside the store to
be allowed (Settings → Untrusted software).

Uninstalling Waves removes the browser; remove its web apps first.

## Passkeys

Passkeys need an authenticator on the phone. Waves works with
[linux-id](https://github.com/pipobscure/linux-id/tree/sailfish), a FIDO2
authenticator that keeps its keys in a software TPM and asks for your
fingerprint or security code through the Sailfish device lock dialog. Install
the four RPMs (`libtpms`, `swtpm`, `vtpm-sailfish`, `linux-id`) from the
[latest vtpm-sailfish release](https://github.com/pipobscure/vtpm-sailfish/releases/latest)
in the same way as Waves. Security keys on USB work without it.

## Password managers

Waves can keep logins in a password manager web app instead of saving them
itself. Add the password manager to the app grid, then enter its address
under **Settings → Password manager**. The browser and every web app then
fill logins from it and offer to save new ones to it. When it is locked,
Waves shows it so you can unlock it: either when you tap a login field, or
only when you pick its name among the keyboard's suggestions, as you choose
in the settings.

The password manager has to support Waves' small credential provider
protocol, described in [doc/credential-provider.md](doc/credential-provider.md).

## How it fits together

Waves is built from Jolla's work on bringing Gecko ESR 153 to the Sailfish
browser, rebased onto Firefox 153.9.0 and completed so that it runs on
current phones. Everything Waves installs lives in its own places, so it
never touches the stock browser or the system WebView that other apps use:

| What | Where |
|---|---|
| App | `/usr/bin/waves`, launcher entry "Waves" |
| Engine, libraries, QML modules | `/usr/lib64/waves` |
| Browser QML and data | `/usr/share/waves` |
| D-Bus | `fyi.pip.waves`, `fyi.pip.waves.ui` |
| Profile | `~/.local/share/fyi.pip/waves` |
| Sandbox | Sailjail profile `waves` |
| Web apps | packages `waves-webapp-<id>`, data in `~/.local/share/fyi.pip/waves/webapps/<id>` |

## Sources

| Component | Repository | Branch |
|---|---|---|
| Engine (EmbedLite + Firefox patch series) | [pipobscure/gecko-dev](https://github.com/pipobscure/gecko-dev) | `sf/esr153` |
| JS components | [pipobscure/embedlite-components](https://github.com/pipobscure/embedlite-components) | `sf/esr153` |
| Browser UI | [pipobscure/sailfish-browser](https://github.com/pipobscure/sailfish-browser) | `sf/esr153` |
| WebView QML | [pipobscure/sailfish-components-webview](https://github.com/pipobscure/sailfish-components-webview) | `sf/esr153` |
| Qt embedding | [sailfishos/qtmozembed](https://github.com/sailfishos/qtmozembed) | `7ddaca3` |
| Firefox | [mozilla-firefox/firefox](https://github.com/mozilla-firefox/firefox) | `FIREFOX_153_9_0esr_RELEASE` + `gecko-dev/rpm/*.patch` |

This repository holds the build: the cross-build of the engine, the staging
that gives the browser components Waves' identity
(`tools/rename-waves.sh`), and the spec that packages everything as one RPM.

## Building

The engine is cross-compiled on a Linux host (rust with the
`aarch64-unknown-linux-gnu` target, clang/lld, cbindgen >= 0.29.4) against a
sysroot exported from a Sailfish SDK aarch64 target; the Sailfish SDK's own
toolchain is too old for Gecko 153. The other components and the RPM are
built with `sfdk` in that target, which also needs `rpm-devel`. `stage.sh`
renders the launcher icon with `rsvg-convert` (librsvg).

The scripts run from a worktree of this repository at
`.claude/worktrees/<name>` (they find the checkout three directories up),
with the component checkouts next to it under `.claude/worktrees/`:
`gecko-dev/` with the Firefox tree, the patch series applied, at
`gecko-dev/gecko-dev`, and `qtmozembed/`, `embedlite-components/`,
`sailfish-components-webview/`, `sailfish-browser/`. The sysroot is
`sysroot-aarch64/`.

```sh
./build-gecko.sh            # configure and build the engine (obj-aarch64/)
./stage.sh                  # install the engine, export and rename the components
cd stage && sfdk -c target=<sdk target> -c no-fix-version build
```

The RPM lands in `stage/RPMS/`.

## Name

Firefox is a trademark of the Mozilla Foundation. Waves is built on Mozilla's
Gecko engine and on Jolla's Sailfish browser, but it is an independent
project, not affiliated with or endorsed by Mozilla or Jolla.
