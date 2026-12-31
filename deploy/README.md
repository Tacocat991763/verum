# Deploying

The server runs three containers with Podman: the database, the website and the background worker. The `.container` files here go in `/etc/containers/systemd/`. Settings are in `/root/.config/verum/` on the server: `auth.env` (Hack Club Auth, `ALLOWED_IDS`), `app.env` and `db.env`.

The server is too small to build the app, so build it on your PC and send it over.

```bash
podman build -t localhost/verum:prod .
```

```bash
podman save localhost/verum:prod | zstd -T0 | ssh screaminbanana@hackclub.app 'zstd -d | podman load'
```

```bash
ssh screaminbanana@hackclub.app 'systemctl restart verum-web verum-worker'
```

## AI rating

A rating machine fetches the work from the server over HTTPS, so nothing has to connect to it. (An `ssh -R` tunnel does not work: the server's SSH gateway refuses port forwarding.)

On the server, in `app.env`: set `VERUM_AI_MODEL`, set `VERUM_AI_WORKER_TOKEN` to a long random value (`openssl rand -hex 32`), leave `VERUM_AI_URL` out, then restart both services. Anyone holding the token can read the text of waiting blocks.

On the machine with the model, install `rater.py` and `verum-rater.service` as described at the top of the service file, with `VERUM_SERVER`, `VERUM_AI_WORKER_TOKEN` and, if the model is elsewhere, `VERUM_MODEL_URL` in `/etc/verum/rater.env`.

Uploads are accepted while the rating machine is off and wait to be rated; the text is kept encrypted for at most 7 days. To have a small model rate first, add `VERUM_AI_SMALL_MODEL` to `app.env` (`VERUM_AI_MODEL` stays the one that decides). No small model has been chosen or tested yet.

## Going back to the old site

```bash
ssh screaminbanana@hackclub.app 'systemctl stop verum-web verum-worker && systemctl enable --now verum'
```
