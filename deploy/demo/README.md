# Public demo

Runs the [demo stack](../../docker-compose.demo.yml) somewhere the internet can
reach it. Synthetic data only. It serves two audiences, each with an account
of their own holding the same data:

- **App Store / TestFlight reviewers**, who cannot join your tailnet. Their
  account is an ordinary, writable one, because the app uploads from the
  reviewer's phone when it signs in. Its password goes in the review notes and
  nowhere else.
- **Anyone who wants to look before installing.** Their account is
  **read-only**: it can be signed in to and looked at, and every change is
  refused. That is what makes it safe to publish its password.

It is the base demo stack plus four changes: a Cloudflare Tunnel in place of
an open port, non-default passwords, the read-only account, and a nightly
wipe-and-reseed.

## Set up

1. **Create the tunnel.** Cloudflare dashboard → Zero Trust → Networks →
   Tunnels → Create a tunnel (Cloudflared). Copy the token from the install
   command it shows, then add a public hostname with service `http://app:8001`.
   Cloudflare creates the DNS record and certificate.

2. **Check out the repo** on the host, separately from any real deployment:

   ```sh
   git clone https://github.com/aderaaij/loopback-training-server.git ~/loopback-demo
   cd ~/loopback-demo
   cp deploy/demo/.env.example deploy/demo/.env   # then fill it in
   ```

3. **Bring it up** (also the command to reset it by hand):

   ```sh
   ./deploy/demo/reset.sh
   ```

4. **Reset it nightly:**

   ```sh
   mkdir -p ~/.config/systemd/user
   cp deploy/demo/loopback-demo-reset.{service,timer} ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now loopback-demo-reset.timer
   ```

   The service file assumes the checkout is at `~/loopback-demo`. User timers
   only run while logged out if lingering is on: `loginctl enable-linger`.

## Take it down

```sh
docker compose --env-file deploy/demo/.env \
  -f docker-compose.demo.yml -f deploy/demo/docker-compose.public.yml down --volumes
systemctl --user disable --now loopback-demo-reset.timer
```

## Things to know

- The reviewers' account (`DEMO_ATHLETE_USERNAME`) is a normal, writable
  account. Anyone holding its password can change it or upload data; the
  nightly reset is what undoes that. Share the password in review notes only.
- A reviewer's phone syncs its own Apple Health data to the demo on sign-in.
  The reset removes it.
- The public account (`DEMO_PUBLIC_USERNAME`) is read-only: the server
  refuses every request from it that is not a read, so its password cannot be
  changed and nothing can be uploaded to it. The dashboard says so on every
  screen. The app can sign in to it too, and then shows the data while every
  upload from the phone fails; point people who want to try the app at their
  own server. Leave `DEMO_PUBLIC_USERNAME` empty and the account is not made.
- Each sign-in makes a token, on either account. The login rate limit (5 per
  minute per visitor) bounds how fast, and the reset clears them.
- That limit is per visitor because `docker-compose.public.yml` tells the
  server to take the visitor's address from the header Cloudflare sets.
  Without that every request counts as coming from the tunnel container, and
  five sign-ins a minute would be the limit for all visitors together.
- The stack tracks the `latest` image; each reset pulls it.
