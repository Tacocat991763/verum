# Deploying

Server settings live in `/root/.config/verum/`. `auth.env` needs `HCA_CLIENT_ID`, `HCA_CLIENT_SECRET`, `ALLOWED_IDS` (who may sign in) and `REVIEWER_IDS`. `session.env` needs `SESSION_KEY`. The Hack Club Auth redirect address is `https://verum.screaminbanana.hackclub.app/auth/callback`.

If you don't know your Hack Club ID, sign in once: the refusal page shows it.

From the tracker folder on your PC, copy the files:

```bash
ssh screaminbanana@hackclub.app 'mkdir -p /tmp/verum-new'
```

```bash
scp -r server.py core.py pii.py rater.py tracker.py logs.py web deploy/verum.service screaminbanana@hackclub.app:/tmp/verum-new/
```

On the server, keep a copy of the old site, then install the new one:

```bash
cp -a /opt/verum /opt/verum.old && cp -r /tmp/verum-new/. /opt/verum/ && cp /opt/verum/verum.service /etc/systemd/system/ && systemctl daemon-reload && systemctl restart verum && systemctl status verum --no-pager
```

## AI rating

The server reaches the model through a tunnel from your PC. Leave this running while you submit:

```bash
ssh -N -R 127.0.0.1:11434:192.168.12.203:11434 screaminbanana@hackclub.app
```

Without it, a submission with recorded blocks is refused and nothing is saved. Try again with the tunnel up.
