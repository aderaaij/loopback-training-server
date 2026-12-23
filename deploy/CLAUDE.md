# Deployment add-ons

Loaded when working in this folder. References to "above", "below" or another section may point to the root `CLAUDE.md`.

**Built-in HTTPS (`deploy/https/caddy.yml`, unreleased after 0.1.18):** an add-on compose
file enabled with `COMPOSE_FILE=docker-compose.yml:deploy/https/caddy.yml` + `DOMAIN=` in
`.env` (override files with `!override`, same pattern as `deploy/demo`; not compose
profiles, because a profile cannot change the `app` service's ports). Things worth not
re-deriving:
- **Caddy does NOT share the app's network namespace** (`network_mode: service:app`),
  tempting as it is (the API would see a loopback peer and trust `X-Forwarded-For` with no
  config). Tested: when the app container restarts on its own — crash, `docker restart` —
  the sidecar is left in a dead namespace and the site stays down until someone restarts
  the sidecar; a plain `docker compose up -d` does not fix it. Any future sidecar
  (Tailscale, cloudflared) has the same problem.
- **Client addresses come from uvicorn's proxy-header handling, not app code**:
  `client_ip()` and slowapi both read `request.client.host`, which uvicorn rewrites from
  `X-Forwarded-For` only for peers in `FORWARDED_ALLOW_IPS` (default: loopback only). The
  Caddy file sets `*`, which is sound only because the same file makes port 8001
  loopback-only; the two settings must stay together.

**Tailscale add-on (`deploy/tailscale/tailscale.yml` + `serve.json`, since 0.1.30):** enabled with `COMPOSE_FILE=docker-compose.yml:deploy/tailscale/tailscale.yml`.
A `tailscale/tailscale` container that is a tailnet device of the server's own, with two
entrances on one name: 8443 for the tailnet (everything) and 443 through Funnel (the
coach's four paths only). Things worth not re-deriving:
- **What is public is the list in `serve.json`**, which Tailscale applies itself
  (`TS_SERVE_CONFIG`; `${TS_CERT_DOMAIN}` in it is filled in by the container, so no name
  is written down). Every other path gets Tailscale's own 404. A path there is a prefix,
  which is why `main.py` refuses `/mcp/…` and friends instead of serving the dashboard.
  A new endpoint an assistant has to call needs a line in that file.
- **No hostname is configured anywhere.** The add-on sets `OAUTH_AUTHORIZATION_PORT=8443`,
  from which the server derives both directions: the approval page is the requesting
  host on 8443 (`approval_origin`), and the coach's public address shown in the
  dashboard's Connect dialog is the dashboard's host without the port
  (`coach_url_for_dashboard`, served as `coachUrl` in `/api/config`). The discovery
  documents themselves are never rewritten: asked on 8443 the server describes the 8443
  entrance, or a client on the tailnet would be told a resource address that is not the
  one it was given.
- **What a new person's device needs is said in the dashboard, from the address alone**
  (`frontend/src/lib/reach.ts`): a Tailscale address, a private one, or a name, which is
  left alone because a public name asks nothing of anybody and cannot be told apart from
  one that only resolves on a VPN. A link to a server a device cannot reach opens no
  page at all, so the invite dialog is the only place this can be said. The approval
  page's address is served as `coachSignInOrigin` in `/api/config`
  (`sign_in_origin_for_dashboard`); it is the dashboard's own unless `PUBLIC_URL` or
  `OAUTH_AUTHORIZATION_ORIGIN` says otherwise, and only then do the invite and Connect
  dialogs name it and try it from the browser. The app has the same test of what a
  Tailscale address is (`ServerReach.swift`): change the two together.
- **It is its own container on the compose network, not a sidecar in the app's network
  namespace**, for the reason given for Caddy above; `serve.json` proxies to `app:8001`.
  It runs Tailscale's userspace networking (the image's default), so it needs no
  `NET_ADMIN` and no `/dev/net/tun`; Serve and Funnel work in that mode.
- **Same pair of settings as the Caddy file**, for the same reason: port 8001 on the
  host's loopback only, and `FORWARDED_ALLOW_IPS=*`. Tailscale overwrites a forged
  `X-Forwarded-For` (checked), so the audit trail showed the real public address for a
  Funnel caller and the 100.x address for a tailnet one.
- **Joining the tailnet needs no auth key**: without `TS_AUTHKEY` the container logs a
  login link. The device's identity is in the `tailscale_state` volume.
- ⚠️ **The image's own start-up (`containerboot`) gives a person 60 seconds to use that
  link**, then exits with "tailscale up failed: context deadline exceeded"; the restart
  makes a new node key and a new link. A link approved late signs in the *old* key: the
  tailnet gains a dead device by the chosen name and the next real one becomes
  `<name>-1`. 0.1.30 shipped with this, because the one test of the link flow was
  approved after 51 seconds; it failed on first real use. Since 0.1.31 the service's
  `command` signs in first with a plain `tailscaled` + `tailscale login` (no time
  limit), only when the state says `NeedsLogin` and there is no `TS_AUTHKEY`, and then
  `exec`s containerboot. Not `tailscale up` for that step: on a node that containerboot
  has already configured it refuses to run without all the flags containerboot used.
- Funnel has to be allowed for the device by the tailnet's policy (`funnel` node
  attribute) and HTTPS certificates enabled; without Funnel the tailnet entrance still
  works. A new Funnel name is found by scanners within a minute of its certificate.
- Tested 2026-11-27 with the repo's own compose file plus the add-on on the dev Mac: a
  whole sign-in through the two entrances with curl (Claude's real client document,
  token, tool call), and the public side probed for everything else. Not repeated from
  claude.ai itself with the container in the path; the same server build was, behind
  host Tailscale.
- With Tailscale already on the host (ardencore), the add-on's device is a second,
  separate one: the host's own Serve entries keep working, since they point at
  `127.0.0.1:8001`, which stays published.
