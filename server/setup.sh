#!/bin/bash
# Sets up the public Fire Atlas server on a fresh Ubuntu 24.04, and can be run again without harm.
# It runs as root and needs DOMAIN, the name of the website. FIRMS_KEY_B64 may hold NASA's map key in
# base64; without it, the website runs and the import waits until the key is in /etc/fireatlas/import.env.
#
#   Caddy (https, ports 80 and 443) -> the website, which only reads -> PostgreSQL and Redis on this server
#   the import, a service of its own, is the only one that writes, and the only one that knows the key
#
# PostgreSQL and Redis have no network address at all. PostgreSQL knows its users by the
# name of the service that asks, so there is no database password that could be stolen.
set -euo pipefail
umask 022
exec > >(tee -a /var/log/fireatlas-setup.log) 2>&1
: "${DOMAIN:?DOMAIN is not set}"
REPO="${REPO:-https://github.com/SAYANDEEP-2003/Fire-Atlas.git}"
APP=/opt/fireatlas
export DEBIAN_FRONTEND=noninteractive
retry() { for n in 1 2 3 4 5 6; do "$@" && return 0; echo "try $n failed"; sleep $((n * 10)); done; return 1; }

# Memory that lives on the disk, so that a large merge never runs the small server out of memory
if [ ! -f /swapfile ] && [ "${SKIP_SWAP:-0}" = 0 ]; then
  fallocate -l 3G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
echo 'vm.swappiness = 20' > /etc/sysctl.d/90-fireatlas.conf

retry apt-get update -q
retry apt-get install -yq git curl ca-certificates python3-venv caddy postgresql-16 redis-server unattended-upgrades ufw

# --- Who may do what ---
for user in fireatlas_web fireatlas_import fireatlas_outside; do
  id "$user" >/dev/null 2>&1 || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$user"
  [ "$user" = fireatlas_outside ] || usermod -aG redis "$user"
done

# --- The program: owned by root, so that no service can change it ---
mkdir -p "$APP"
[ -d "$APP/app/.git" ] || retry git clone -q --depth 1 --branch main "$REPO" "$APP/app"
[ -x "$APP/venv/bin/python" ] || python3 -m venv "$APP/venv"
retry "$APP/venv/bin/pip" install -q --no-cache-dir --require-hashes --only-binary :all: -r "$APP/app/backend/requirements-server.txt"

# --- PostgreSQL: only through a local socket, no network address ---
cat > /etc/postgresql/16/main/conf.d/fireatlas.conf <<'CONF'
listen_addresses = ''
max_connections = 30
shared_buffers = 128MB
effective_cache_size = 400MB
work_mem = 8MB
maintenance_work_mem = 64MB
wal_level = minimal
max_wal_senders = 0
max_wal_size = 2GB
wal_compression = on
synchronous_commit = off
random_page_cost = 1.3
jit = off
log_min_duration_statement = -1
CONF
cat > /etc/postgresql/16/main/pg_hba.conf <<'CONF'
# Who may enter: the two services under their own names, and the system's own administrator. Nobody else, and nobody from a network.
local  fireatlas  fireatlas_import  peer
local  fireatlas  fireatlas_web     peer
local  all        postgres          peer
CONF
systemctl enable postgresql
systemctl restart postgresql@16-main
for _ in $(seq 30); do runuser -u postgres -- psql -qc 'SELECT 1' >/dev/null 2>&1 && break; sleep 1; done
cd "$APP/app/backend"
SOCKET='host=/var/run/postgresql'
runuser -u postgres -- env ADMIN_DATABASE_URL="postgresql:///postgres?$SOCKET" "$APP/venv/bin/python" -B -m fireatlas.cli server-setup users
runuser -u fireatlas_import -- env IMPORT_DATABASE_URL="postgresql:///fireatlas?$SOCKET" "$APP/venv/bin/python" -B -m fireatlas.cli server-setup tables

# --- Redis: only through a local socket, 64 MB, nothing on the disk ---
cat > /etc/redis/fireatlas.conf <<'CONF'
port 0
unixsocket /run/redis/redis-server.sock
unixsocketperm 770
maxmemory 64mb
maxmemory-policy allkeys-lru
save ""
appendonly no
CONF
chmod 644 /etc/redis/fireatlas.conf
grep -q '^include /etc/redis/fireatlas.conf' /etc/redis/redis.conf || echo 'include /etc/redis/fireatlas.conf' >> /etc/redis/redis.conf
systemctl enable redis-server
systemctl restart redis-server

# --- Settings: the files belong to root, and the system hands each service only its own ---
mkdir -p /etc/fireatlas
chmod 700 /etc/fireatlas
(
  umask 077
  cat > /etc/fireatlas/web.env <<CONF
PUBLIC_SITE=$DOMAIN
DATABASE_URL=postgresql:///fireatlas?$SOCKET&user=fireatlas_web
REDIS_URL=unix:///run/redis/redis-server.sock
FIREATLAS_DATA_DIR=/var/lib/fireatlas-web
CONF
  if [ -n "${FIRMS_KEY_B64:-}" ] || [ ! -f /etc/fireatlas/import.env ]; then
    cat > /etc/fireatlas/import.env <<CONF
FIRMS_API_KEY=$(printf '%s' "${FIRMS_KEY_B64:-}" | base64 -d | tr -cd '0-9A-Za-z_-')
DATABASE_URL=postgresql:///fireatlas?$SOCKET&user=fireatlas_import
REDIS_URL=unix:///run/redis/redis-server.sock
FIREATLAS_DATA_DIR=/var/lib/fireatlas-import
CONF
  fi
)
unset FIRMS_KEY_B64

# --- The three services, each in a box of its own ---
box() {
  cat <<UNIT
User=$1
Group=$1
$4
WorkingDirectory=$APP/app/backend
Environment=OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
StateDirectory=$2
StateDirectoryMode=0700
UMask=0077
Restart=always
NoNewPrivileges=yes
CapabilityBoundingSet=
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
ProtectProc=invisible
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
SystemCallFilter=@system-service
SystemCallFilter=~@privileged @resources
SystemCallErrorNumber=EPERM
RestrictAddressFamilies=$3
InaccessiblePaths=/etc/fireatlas
UNIT
}
cat > /etc/systemd/system/fireatlas-web.service <<UNIT
[Unit]
Description=Fire Atlas, the website
After=network-online.target postgresql@16-main.service redis-server.service
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
EnvironmentFile=/etc/fireatlas/web.env
ExecStart=$APP/venv/bin/python -m uvicorn fireatlas.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-server-header --no-proxy-headers --limit-concurrency 80 --timeout-keep-alive 20 --log-level warning
RestartSec=3
MemoryMax=420M
IPAddressDeny=any
IPAddressAllow=localhost
$(box fireatlas_web fireatlas-web "AF_INET AF_UNIX" SupplementaryGroups=redis)

[Install]
WantedBy=multi-user.target
UNIT
# Weather and news come from the internet. The part that fetches them can reach neither the database nor any key but that of the
# translator, which is in a file of its own if there is one. A new set-up does not touch that file.
cat > /etc/systemd/system/fireatlas-outside.service <<UNIT
[Unit]
Description=Fire Atlas, weather and news of a day
After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
Environment=PUBLIC_SITE=$DOMAIN FIREATLAS_DATA_DIR=/var/lib/fireatlas-outside
EnvironmentFile=-/etc/fireatlas/translate.env
ExecStart=$APP/venv/bin/python -m uvicorn --factory fireatlas.outside:create_app --host 127.0.0.1 --port 8001 --no-access-log --no-server-header --no-proxy-headers --limit-concurrency 20 --timeout-keep-alive 20 --log-level warning
RestartSec=5
MemoryMax=150M
# Azure tells every program on a server about that server at these addresses. Ours do not need to know.
IPAddressDeny=169.254.0.0/16 168.63.129.16
InaccessiblePaths=-/run/postgresql -/run/redis -/var/lib/postgresql
$(box fireatlas_outside fireatlas-outside "AF_INET AF_INET6 AF_UNIX" "")

[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/systemd/system/fireatlas-import.service <<UNIT
[Unit]
Description=Fire Atlas, the import from NASA
After=network-online.target postgresql@16-main.service redis-server.service
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
EnvironmentFile=/etc/fireatlas/import.env
ExecStart=$APP/venv/bin/python -m fireatlas.cli keep-up
RestartSec=60
Nice=10
CPUWeight=20
IOWeight=20
MemoryHigh=550M
# Azure tells every program on a server about that server at these addresses. Ours do not need to know.
IPAddressDeny=169.254.0.0/16 168.63.129.16
$(box fireatlas_import fireatlas-import "AF_INET AF_INET6 AF_UNIX" SupplementaryGroups=redis)

[Install]
WantedBy=multi-user.target
UNIT

# --- A backup every Sunday, kept until the next one is complete ---
cat > "$APP/backup.sh" <<'BACKUP'
#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /var/backups/fireatlas
chown postgres: /var/backups/fireatlas
cd /
[ "$(df --output=avail -BG /var/backups | tail -1 | tr -dc 0-9)" -gt 15 ] || { echo "Not enough room for a backup"; exit 1; }
runuser -u postgres -- pg_dump --format=custom --compress=zstd:3 --file=/var/backups/fireatlas/new.dump fireatlas
mv /var/backups/fireatlas/new.dump /var/backups/fireatlas/fireatlas.dump
BACKUP
cat > /etc/systemd/system/fireatlas-backup.service <<UNIT
[Unit]
Description=Back up the Fire Atlas record

[Service]
Type=oneshot
Nice=15
IOSchedulingClass=idle
ExecStart=$APP/backup.sh
UNIT
cat > /etc/systemd/system/fireatlas-backup.timer <<'UNIT'
[Unit]
Description=A Fire Atlas backup every Sunday night in India

[Timer]
OnCalendar=Sun 20:30 UTC
Persistent=yes

[Install]
WantedBy=timers.target
UNIT

# --- A push to main reaches the server within ten minutes. A version that does not start is taken back ---
cat > "$APP/update.sh" <<'UPDATE'
#!/bin/bash
set -euo pipefail
cd /opt/fireatlas/app
old=$(git rev-parse HEAD)
git fetch -q --depth 1 origin main
new=$(git rev-parse FETCH_HEAD)
[ "$old" = "$new" ] && exit 0
use() {
  git reset -q --hard "$1"
  /opt/fireatlas/venv/bin/pip install -q --no-cache-dir --require-hashes --only-binary :all: -r backend/requirements-server.txt || return 1
  (cd backend && runuser -u fireatlas_import -- env IMPORT_DATABASE_URL='postgresql:///fireatlas?host=/var/run/postgresql' \
    /opt/fireatlas/venv/bin/python -B -m fireatlas.cli server-setup tables) || return 1
  systemctl restart fireatlas-web fireatlas-outside
  for _ in $(seq 60); do curl -fsS -o /dev/null http://127.0.0.1:8000/api/v1/health 2>/dev/null && return 0; sleep 1; done
  return 1
}
if git diff --quiet "$old" "$new" -- backend; then git reset -q --hard "$new"; exit 0; fi
if use "$new"; then echo "now at $new"; else echo "$new did not start, back to $old"; use "$old"; fi
systemctl try-restart fireatlas-import
UPDATE
cat > /etc/systemd/system/fireatlas-update.service <<UNIT
[Unit]
Description=Bring Fire Atlas up to date with GitHub
After=network-online.target

[Service]
Type=oneshot
ExecStart=$APP/update.sh
UNIT
cat > /etc/systemd/system/fireatlas-update.timer <<'UNIT'
[Unit]
Description=Look for a new Fire Atlas version every ten minutes

[Timer]
OnBootSec=5min
OnUnitInactiveSec=10min

[Install]
WantedBy=timers.target
UNIT
chmod 755 "$APP/update.sh" "$APP/backup.sh"

# --- https: Caddy gets the certificate and renews it by itself ---
cat > /etc/caddy/Caddyfile <<CADDY
{
	admin off
	servers {
		max_header_size 32KB
		timeouts {
			read_header 10s
			read_body 10s
			write 2m
			idle 2m
		}
	}
}
$DOMAIN {
	${CADDY_TLS:-}
	request_body {
		max_size 1KB
	}
	header {
		Strict-Transport-Security "max-age=31536000"
		-Server
	}
	@outside path /api/v1/day/*/weather /api/v1/day/*/news
	reverse_proxy @outside 127.0.0.1:8001 {
		header_up X-Forwarded-For {remote_host}
	}
	reverse_proxy 127.0.0.1:8000 {
		header_up X-Forwarded-For {remote_host}
	}
}
CADDY

# --- The outside: only 80 and 443. The server has no remote login ---
if [ "${SKIP_FIREWALL:-0}" = 0 ]; then
  ufw --force reset >/dev/null
  ufw default deny incoming
  ufw default allow outgoing
  ufw allow 80/tcp
  ufw allow 443/tcp
  ufw --force enable
fi
systemctl disable --now ssh.service ssh.socket 2>/dev/null || true
systemctl mask ssh.service ssh.socket 2>/dev/null || true
cat > /etc/apt/apt.conf.d/52fireatlas <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "21:30";
CONF
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nSystemMaxUse=100M\n' > /etc/systemd/journald.conf.d/size.conf

systemctl daemon-reload
systemctl enable --now fireatlas-web.service fireatlas-outside.service fireatlas-update.timer fireatlas-backup.timer
systemctl enable caddy
systemctl restart fireatlas-web fireatlas-outside caddy
for _ in $(seq 60); do curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1 && break; sleep 1; done
curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null && echo "Fire Atlas is running for https://$DOMAIN"
if grep -q '^FIRMS_API_KEY=.' /etc/fireatlas/import.env; then
  systemctl enable fireatlas-import.service
  systemctl restart fireatlas-import.service
  echo "The import from NASA has started. Its progress is at https://$DOMAIN/progress"
else
  echo "The import waits for NASA's key in /etc/fireatlas/import.env. After that: systemctl enable --now fireatlas-import"
fi
