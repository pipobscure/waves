# Credential providers

Waves can keep logins in a password manager web app instead of its own
`logins.json`. The password manager is the *credential provider*. It is a
web app from the app grid, and the person names it by its address in
**Settings → Password manager**.

The provider stores logins and keeps their passwords. It also decides which
of its logins belong to a page. Waves does the rest: it finds login forms,
fills them, and offers to save what the person typed. Every Waves window uses
the same provider: the browser and each web app.

This document is for people writing a password manager that works with
Waves.

## What the person sees

- **Unlocked provider:** logins fill in as pages load, as they do with
  passwords saved in the browser. The keyboard suggests the usernames.
- **Locked provider:** Waves shows the provider so the person can unlock it,
  then goes back to the page and fills it in. A setting decides when that
  happens:
  - when the person taps a login field (once per page), or
  - only when the person picks the provider's name, which the keyboard
    offers among its suggestions (🔑 *name*) for a username or password
    field, with or without a form around it.

  The keyboard offers that suggestion with either setting. Picking it fills
  the form of the field the person is in. If the person goes back without
  unlocking, the page is left alone.
- **Saving:** when the person signs in with a new login or a changed
  password, Waves asks whether to save it. If they say yes, the provider gets
  the login. It is unlocked first if it has to be.
- **Settings:** the browser's own password list is hidden while a provider is
  in use. The provider lists its logins itself.

The provider runs in its own Waves instance as a web app, with its own
profile. Its page is what the person sees when they unlock it. When Waves
needs a provider that is not running, it starts it. Until the provider is
running and unlocked, Waves finds no logins.

## The protocol

The provider's page and Waves talk with DOM events on the page's `window`,
using `CustomEvent` with the message in `detail`. Waves only listens to a
page that meets all three conditions:

- it runs in the provider's own web app;
- it is a top-level document;
- its address is on the provider's origin, under the path of the provider
  address in the settings.

Other browsers never send these events, so a page that implements the
protocol works anywhere. It just never gets requests.

### Announcing

The page tells Waves it is a provider, and whether it is locked. It does this
when it has loaded, and again whenever it locks or unlocks:

```js
window.dispatchEvent(new CustomEvent("credentialprovider", {
  detail: { version: 1, locked: true },
}));
```

Waves answers the first announcement of each page load:

```js
window.addEventListener("credentialhost", event => {
  // event.detail: { version: 1 }
  // Running as the provider of a Waves instance.
});
```

Announce early and announce every change. Waves uses the latest announcement
to decide whether to send requests or to show the page for unlocking. An
announcement with `locked: false` also completes a pending `unlock` request.

### Requests and responses

Waves sends requests as `credentialrequest` events. The page answers each one
that has an `id` with a `credentialresponse` event that carries the same `id`
and either a `result` or an `error`:

```js
window.addEventListener("credentialrequest", async event => {
  const request = event.detail;
  try {
    const result = await handle(request);
    respond({ id: request.id, result });
  } catch (e) {
    respond({ id: request.id, error: { code: e.code || "failed", message: String(e.message || "") } });
  }
});

function respond(detail) {
  window.dispatchEvent(new CustomEvent("credentialresponse", { detail }));
}
```

Answer within 15 seconds, except for `unlock`, which waits for the person.

#### `search`

Finds the logins for a page.

```js
{ id, type: "search", origin: "https://example.com", formActionOrigin: "https://example.com", httpRealm: null }
```

| Field | Meaning |
| --- | --- |
| `origin` | The origin of the page with the login form, or of the site that asks for HTTP authentication. |
| `formActionOrigin` | Where the form is sent: an origin, `""` when unknown, or `null` for HTTP authentication. |
| `httpRealm` | The realm for HTTP authentication, otherwise `null`. |

Result:

```js
{ logins: [ { id: "a1b2", username: "pip", password: "…" } ] }
```

Each login has an `id` that stays the same for that login, plus `username`
and `password`. It can also have `timeCreated`, `timeLastUsed` and
`timePasswordChanged`, in milliseconds since the epoch.

Return the logins that belong to `origin`, using the provider's own matching
rules. Waves fills them into any form of the page and does not filter them
again. Return an empty list when there are none. Return the error `locked`
while locked.

#### `save`

Stores a login the person chose to save.

```js
{ id, type: "save", origin, formActionOrigin, httpRealm, username, password, usernameField, passwordField }
```

`usernameField` and `passwordField` are the `name` attributes of the form's
fields, or `""`.

Result: `{ login: { id, username, password } }`

`save` is an upsert. If the provider already has a login for the origin with
the same username, change its password rather than adding a second login.
Waves cannot always tell: while the provider was locked it saw no logins, so
it may offer to save a login the provider already has.

#### `update`

Changes a login that `search` returned, after the person agreed to save a
changed password.

```js
{ id, type: "update", loginId: "a1b2", origin, username, password }
```

Result: `{ login: { id, username, password } }`

#### `unlock`

Sent when Waves needs the provider unlocked. By then Waves is already
showing the provider's window. Show the unlock screen, then answer with an
empty `result` once the person has unlocked, or announce `locked: false`.
If the person leaves without unlocking, Waves sends a `cancel` and stops
waiting.

```js
{ id, type: "unlock" }
```

Waves sends no `unlock` while it believes the page is unlocked.

#### `cancel`

Waves no longer needs the answer to an earlier request. It has no `id` and
expects no response.

```js
{ type: "cancel", requestId: "7" }
```

### Errors

| Code | When |
| --- | --- |
| `locked` | The provider is locked. Waves unlocks it first when the person is saving or asked to fill. |
| `cancelled` | The person declined. |
| `not-found` | `update` named a login (`loginId`) the provider does not have. |
| `unsupported` | The request type is unknown. |
| `failed` | Anything else; put the details in `message`. |

## Security notes

- Waves sends requests only to the page of the web app the person named,
  and only on that app's origin and path. Other pages in that app, and pages
  in other apps or tabs, never see a request.
- Waves gives a login only to the page whose `origin` it asked about. It
  takes the origin from the page that holds the form, never from the page's
  scripts.
- The provider decides what belongs to a page. A careful provider matches by
  host, and does not offer a login to a page that only shares the site's
  registrable domain unless the person asked for that.
- Answers pass through the Waves instances on the device over the session
  D-Bus. They are not stored, but a process that can talk to Waves' D-Bus
  names can read them. Waves runs in its own sandbox, which keeps other apps
  out.

## How Waves implements it

| Part | Where |
| --- | --- |
| Login storage that asks the provider | `embedlite-components`: `jscomps/passwordmgr/passwordstorage.sys.mjs` replaces Gecko's `resource://passwordmgr/passwordstorage.sys.mjs` |
| Requests from the engine | `embedlite-components`: `EmbedLiteCredentials.sys.mjs`, observer topics `embed:credentials` and `embedui:credentials` |
| Unlock on focus, refilling forms | `embedlite-components`: the `EmbedLiteCredentials` window actor |
| The keyboard's unlock suggestion | `embedlite-components`: `jsscripts/FormAssistant.js` |
| D-Bus between instances | `sailfish-browser`: `apps/browser/credentials.cpp`. Each instance calls `request(json)` on `/credentials`, interface `fyi.pip.waves.credentials`, of the provider app's name `fyi.pip.waves.webapp.<id>` |
| Page bridge | `sailfish-browser`: `apps/shared/CredentialProvider.js`, loaded into every web app |
| Settings | dconf `/apps/waves/settings/credential_provider` (address) and `credential_unlock` (`focus` or `keyboard`) |

`tools/credential-provider-test.html` is a minimal provider for trying this
out. It keeps logins in memory and has a lock button.
