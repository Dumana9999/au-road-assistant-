#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(id -u)" -eq 0 || { echo "Run as root"; exit 1; }
test -d /var/www/html || { echo "Web root /var/www/html not found"; exit 1; }
command -v python3 >/dev/null
install -d -m 755 /opt/driver2040-bg /var/www/html/driver2040-bg
install -m 755 driver2040-api-bg.py /opt/driver2040-bg/check.py
cat >/opt/driver2040-bg/refresh.sh <<'EOF'
#!/bin/bash
set -eu
d=/var/www/html/driver2040-bg
tmp=$(mktemp "$d/.status.XXXXXX")
trap 'rm -f "$tmp"' EXIT
python3 /opt/driver2040-bg/check.py >"$tmp" || test -s "$tmp"
chmod 644 "$tmp"
mv -f "$tmp" "$d/status.json"
EOF
chmod 755 /opt/driver2040-bg/refresh.sh
cat >/etc/systemd/system/driver2040-bg.service <<'EOF'
[Unit]
Description=DRIVER 2040 Bulgaria API status
After=network-online.target
[Service]
Type=oneshot
ExecStart=/opt/driver2040-bg/refresh.sh
PrivateTmp=true
NoNewPrivileges=true
EOF
cat >/etc/systemd/system/driver2040-bg.timer <<'EOF'
[Unit]
Description=Refresh Bulgaria road API diagnostic
[Timer]
OnBootSec=30s
OnUnitActiveSec=5min
Unit=driver2040-bg.service
[Install]
WantedBy=timers.target
EOF
cat >/var/www/html/driver2040-bg/index.html <<'EOF'
<!doctype html><html lang="bg"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DRIVER 2040 | АПИ България</title><style>body{background:#101820;color:#fff;font:18px system-ui;margin:20px}main{max-width:760px;margin:auto}section{background:#1f2933;padding:18px;margin:12px 0;border:1px solid #536474}h1{font-size:26px}small{color:#c7d4e2}a{color:#90c7ff}</style><main><h1>DRIVER 2040 | АПИ България</h1><section><strong>Връзка с АПИ</strong><p id="status">Проверка…</p><small id="date"></small></section><section>HTTP: <span id="http">—</span></section><section>Разпознати записи: <span id="records">—</span></section><section>Ограничение на скоростта: няма реални данни</section><section>Опасности 5 км напред: няма реални данни по маршрута</section><a href="/">Към старата карта</a></main><script>
async function refresh(){try{const r=await fetch('status.json',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();const stale=!d.checked_at||Date.now()-Date.parse(d.checked_at)>10*60000;document.getElementById('status').textContent=stale?'Остаряла проверка — няма актуални данни':d.message;document.getElementById('date').textContent=d.checked_at?'Последна проверка: '+new Date(d.checked_at).toLocaleString('bg-BG'):'';document.getElementById('http').textContent=d.http??'—';document.getElementById('records').textContent=stale?'—':d.records??'Непотвърдени';}catch(e){document.getElementById('status').textContent='Няма реални данни — '+e.message;document.getElementById('records').textContent='—';document.getElementById('http').textContent='—';}}refresh();setInterval(refresh,30000);
</script></html>
EOF
systemctl daemon-reload
systemctl enable --now driver2040-bg.timer
systemctl start driver2040-bg.service
cat /var/www/html/driver2040-bg/status.json
echo "Panel path: /driver2040-bg/"
