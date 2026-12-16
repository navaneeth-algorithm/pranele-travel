#!/usr/bin/env bash
# Set up a local Frappe 16 + Frappe CRM + pranele_travel test site.
# Run it from an empty folder, outside this repo, for example:
#     mkdir -p ~/projects/frappe-crm-local && cd ~/projects/frappe-crm-local
#     bash ~/projects/pranele_travel/docs/setup-crm-local.sh
# The bench links to the clone this script sits in (or to $PRANELE_DIR if set),
# so switching branches in that clone is what the test site runs.
# Takes 10-20 minutes. Needs Docker, git and curl, plus:
#     sudo apt install -y build-essential pkg-config libmariadb-dev mariadb-client cron
set -e
HERE="$(pwd)"
# The pranele_travel clone this script belongs to (worked out before any cd).
PRANELE="${PRANELE_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

echo "== 1/6 Database and Redis in Docker (MariaDB on port 3307, Redis on 6380)"
docker start crm-mariadb 2>/dev/null || docker run -d --name crm-mariadb -p 3307:3306 \
	-e MARIADB_ROOT_PASSWORD=root --restart unless-stopped mariadb:11.8 \
	--character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci
docker start crm-redis 2>/dev/null || docker run -d --name crm-redis -p 6380:6379 \
	--restart unless-stopped redis:7-alpine

echo "== 2/6 Python 3.14 and the bench tool"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv python install 3.14
uv tool install frappe-bench 2>/dev/null || true

echo "== 3/6 Node 24 and yarn"
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] || curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
. "$NVM_DIR/nvm.sh"
nvm install 24
nvm use 24
npm install -g yarn

echo "== 4/6 Frappe 16"
if [ -d frappe-bench ] && [ ! -x frappe-bench/env/bin/python ]; then
	echo "frappe-bench exists but is incomplete. Move it away first: mv frappe-bench frappe-bench-old"
	exit 1
fi
[ -d frappe-bench ] || bench init --frappe-branch version-16 --python "$(uv python find 3.14)" \
	--skip-redis-config-generation frappe-bench
cd frappe-bench
bench set-config -g db_host 127.0.0.1
bench set-config -g db_port 3307
bench set-config -g redis_cache redis://127.0.0.1:6380
bench set-config -g redis_queue redis://127.0.0.1:6380
bench set-config -g redis_socketio redis://127.0.0.1:6380
sed -i '/^redis/d' Procfile

echo "== 5/6 Frappe CRM and pranele_travel"
[ -d apps/crm ] || bench get-app https://github.com/frappe/crm --branch main
# Use your own clone, so switching branches there is what the test site runs.
if [ ! -e apps/pranele_travel ]; then
	ln -s "$PRANELE" apps/pranele_travel
	./env/bin/python -m pip install -q -e apps/pranele_travel || uv pip install -e apps/pranele_travel --python env/bin/python
	grep -qx pranele_travel sites/apps.txt || printf '\npranele_travel\n' >> sites/apps.txt
	sed -i '/^$/d' sites/apps.txt
fi

echo "== 6/6 Test site crm-test.localhost"
bench new-site crm-test.localhost --force --db-root-password root --admin-password admin \
	--mariadb-user-host-login-scope='%'
bench --site crm-test.localhost install-app crm
bench --site crm-test.localhost install-app pranele_travel
bench --site crm-test.localhost set-config developer_mode 1
bench --site crm-test.localhost set-config allow_tests true
bench --site crm-test.localhost set-config mute_emails 1
bench use crm-test.localhost
bench build --app pranele_travel   # links the app's images (logo) into sites/assets

echo
echo "Done. Start it with:  cd $HERE/frappe-bench && bench start"
echo "Then open http://crm-test.localhost:8000/crm  (Administrator / admin)"
