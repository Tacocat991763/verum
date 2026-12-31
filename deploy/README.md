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

The server reaches the model through a tunnel from your PC. Leave this running while you submit:

```bash
ssh -N -R 127.0.0.1:11434:192.168.12.203:11434 screaminbanana@hackclub.app
```

Uploads are accepted without the tunnel and wait to be rated; the text is kept encrypted for at most 7 days. To have a small model rate first, add `VERUM_AI_SMALL_MODEL` to `app.env` (`VERUM_AI_MODEL` stays the one that decides). No small model has been chosen or tested yet.

## Going back to the old site

```bash
ssh screaminbanana@hackclub.app 'systemctl stop verum-web verum-worker && systemctl enable --now verum'
```
