# CW Consultants – Production Deployment Guide

**Stack:** a Hetzner Cloud VPS (Ubuntu 24.04) runs Docker Compose with the Flask/gunicorn app and Caddy (automatic HTTPS). The database is **MongoDB Atlas** (managed). Uploaded files go on a Docker volume on the VPS and are backed up every night.

```
Browser ──HTTPS──> Caddy (80/443) ──> app: gunicorn + Flask + TensorFlow + Tesseract
                                         │
                                         ├── /data/uploads  (Docker volume, nightly backup)
                                         └── MongoDB Atlas  (TLS, IP-allow-listed)
```

**Monthly cost:** about €6 for Hetzner CX23 (2 vCPU / 4 GB / 40 GB), about €1.20 for Hetzner backups, €0 for Atlas M0, plus a domain (about $10 a year).

---

## 1. Prerequisites (on your PC)
1. A domain name, e.g. `cwconsultants.com`. You will point `app.cwconsultants.com` at the server.
2. An SSH key. If you don't have one, create it in PowerShell:
   ```powershell
   ssh-keygen -t ed25519 -C "cw-server"
   ```
   The public key is in `C:\Users\<you>\.ssh\id_ed25519.pub`.
3. The code pushed to a **private** GitHub repository. Check that `.env`, `data/` and `static/uploads/` are **not** committed; `.gitignore` already excludes them.

## 2. Create the database (MongoDB Atlas)
1. Sign up at https://cloud.mongodb.com and create a **free M0** cluster. Pick region **AWS Mumbai (ap-south-1)**, or Frankfurt if the server is in Germany.
2. **Database Access** → add a user, e.g. `cwapp`, with a long generated password and the role *Read and write to any database*.
3. **Network Access** → add the VPS public IP once you have it (step 3). Do **not** use `0.0.0.0/0`.
4. **Connect → Drivers** → copy the connection string and add the database name:
   `mongodb+srv://cwapp:<password>@cluster0.xxxxx.mongodb.net/candidate_registration?retryWrites=true&w=majority`

> M0 has no automatic backups. Step 9 adds a nightly `mongodump`.

## 3. Create the server (Hetzner Cloud)
1. Sign up at https://console.hetzner.cloud and create a project.
2. **Add Server**:
   - Location: **Nuremberg/Falkenstein/Helsinki**
   - Image: **Ubuntu 24.04**
   - Type: **Shared vCPU → Cost-Optimized → CX23** (4 GB RAM). Don't pick a 2 GB plan: TensorFlow needs the memory.
   - SSH key: paste your `id_ed25519.pub`
   - Tick **Backups** (+20%)
   - Firewall: create one allowing inbound **TCP 22, 80, 443** and **UDP 443** only.
3. Note the server's IPv4 address. Add it to the Atlas Network Access list (step 2.3).

## 4. Point the domain at the server
At your domain registrar's DNS settings, add an **A record**: `app` → `<server IPv4>` (TTL 300). Wait until it resolves:
```powershell
nslookup app.cwconsultants.com
```

## 5. Prepare the server
```bash
ssh root@<server-ip>

# Updates, firewall, automatic security patches, swap
apt update && apt -y upgrade
apt -y install ufw fail2ban unattended-upgrades git
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443 && ufw --force enable
dpkg-reconfigure -f noninteractive unattended-upgrades
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# Docker
curl -fsSL https://get.docker.com | sh

# Non-root deploy user
adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
mkdir -p /home/deploy/.ssh && cp ~/.ssh/authorized_keys /home/deploy/.ssh/
chown -R deploy:deploy /home/deploy/.ssh

# Disable root and password SSH logins
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/; s/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart ssh
exit
```

## 6. Deploy the app
```bash
ssh deploy@<server-ip>
git clone https://github.com/<owner>/<repo>.git cw && cd cw
#   (for a private repo, use a GitHub deploy key or a fine-grained read-only token)

cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"   # copy the output
nano .env
```
Fill in `.env`:
```
APP_ENV=production
SECRET_KEY=<the long random string>
MONGO_URI=<your Atlas connection string>
DOMAIN=app.cwconsultants.com
```
Then:
```bash
chmod 600 .env
docker compose up -d --build        # first build takes ~5-10 minutes
docker compose ps                   # both containers should be "running"/"healthy"
docker compose logs -f app          # Ctrl+C to stop watching
```
Caddy gets the HTTPS certificate automatically within a minute.

## 7. Create the first admin user
```bash
docker compose exec app flask --app app auth create-admin admin --name "Administrator"
```
You'll be prompted for a password (at least 10 characters, with letters and numbers). Open `https://app.cwconsultants.com`, log in, then go to **user menu → Manage Users** to add a `staff` account for each employee.

## 8. Move existing uploads (only if you have old data)
Old versions stored files in `static/uploads/`. That folder is now blocked from the web. Copy the files into the private volume:
```bash
# from your PC:
scp -r static/uploads/* deploy@<server-ip>:~/old_uploads/
# on the server:
docker compose cp ~/old_uploads/. app:/data/uploads/
```
Old database paths like `uploads/photos/x.jpg` are still recognised.

## 9. Backups (nightly)
```bash
mkdir -p ~/backups
crontab -e
```
Add these lines (replace the URI):
```
# 02:30 uploads volume
30 2 * * * docker run --rm -v cw_uploads:/data -v /home/deploy/backups:/b alpine tar czf /b/uploads-$(date +\%F).tgz -C /data . && find /home/deploy/backups -name 'uploads-*' -mtime +14 -delete
# 02:45 database
45 2 * * * docker run --rm -v /home/deploy/backups:/b mongo:7 mongodump --uri="mongodb+srv://..." --gzip --archive=/b/db-$(date +\%F).gz && find /home/deploy/backups -name 'db-*' -mtime +14 -delete
```
Hetzner's server backups copy `~/backups` off-site every day. Check them now and then.
Check the volume name with `docker volume ls`; it's usually `cw_uploads`.

## 10. Updating the app later
```bash
ssh deploy@<server-ip>
cd cw && git pull
docker compose up -d --build
docker image prune -f
```

## 11. Post-deploy checklist
- [ ] `https://app.../healthz` returns `{"status":"ok"}`
- [ ] Every page except `/login` redirects to the login page when logged out
- [ ] `https://app.../static/uploads/...` returns 404
- [ ] http:// redirects to https://
- [ ] The camera works on a phone. Browsers allow the camera only over HTTPS.
- [ ] Security headers score A at https://securityheaders.com
- [ ] The default/test admin password has been changed
- [ ] Backups appear in `~/backups` the next morning

## Troubleshooting
| Symptom | Fix |
|---|---|
| `SECRET_KEY environment variable must be set` | `.env` is missing, or `SECRET_KEY` is empty |
| `/healthz` → `db_unavailable` | The server IP isn't on the Atlas Network Access list, or the URI/password is wrong (URL-encode special characters) |
| Caddy has no certificate | The DNS A record doesn't point to the server yet, or ports 80/443 are blocked |
| Container restarts, OOM in logs | Use the 4 GB plan and make sure swap is on |
| Upload fails with "too large" | Raise `MAX_UPLOAD_MB` in `.env` **and** `max_size` in `Caddyfile` |

## Alternative: lower latency from Sri Lanka
Use a DigitalOcean **Basic 4 GB droplet in Bangalore (BLR1)** (about $24/mo) instead of Hetzner. Steps 4 to 11 are identical. Pick the Atlas region *Mumbai*.
