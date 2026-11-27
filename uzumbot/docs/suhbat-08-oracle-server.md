# Suhbat 08 (2026-11-27) — Oracle serverga ko'chish (uzumbot + choyxona)

## Server
- Oracle Cloud, Ubuntu 24.04, x86_64, 2 vCPU, **952 MB RAM** (+ 2 GB swap qo'shildi), disk 45 GB.
- IP 84.12.165.209; `uzumbot.duckdns.org` va `choyxona.duckdns.org` shu IP ga.
- SSH: `ssh -i ~/.ssh/oracle_bot_2026-11-27b.key ubuntu@84.12.165.209`
  (Downloads'dagi `ssh-key-2026-11-27 (1).key`; bugungi ikkinchi kalit `ssh-key-2026-11-27.key` mos KELMAYDI).
- Paketlar: nginx 1.24, certbot 2.9, Python 3.12 venv, Node 22 LTS (/usr/local, sha256 tekshirilgan),
  cloudflared, fonts-dejavu (Segoe UI o'rniga), iptables-persistent.
- iptables: 80/443 qoidalari **5-o'ringa** (REJECT dan oldin) qo'yildi. Yo'riqnomadagi `-I INPUT 6`
  bu serverda REJECT dan keyin tushardi va ishlamasdi.

## Xizmatlar (systemd, server yoqilganda o'zi ishga tushadi — qayta yuklash bilan sinaldi)
| Xizmat | Kod | Port | Log |
|---|---|---|---|
| `uzumbot` | ~/taobao-uzum (GitHub, `git pull`) | 127.0.0.1:8088 | `journalctl -u uzumbot -f` |
| `choyxona` | ~/choyxona (BuraDurak108) | 3001 | `journalctl -u choyxona -f` |
nginx: `/etc/nginx/sites-available/{uzumbot,choyxona}` (choyxona — WebSocket bilan).

## Ko'chirilgan ma'lumot
- uzumbot: `.env` (WEBAPP_URL/TUNNEL server uchun), `data/bot.db` (sqlite backup API, integrity ok).
- choyxona: `server/.env` (MINI_APP_URL=https://choyxona.duckdns.org), `server/data/users.json`.
- Windows'dagi "UzumBot" vazifasi to'xtatildi; o'chirish (Disable) admin huquqini talab qiladi.

## SSL va 3-bot (o'sha kuni)
- Security List'da 80/443 ochildi -> `enable-ssl.sh` uchala domenga Let's Encrypt oldi
  (http -> https 301, certbot.timer avtomatik yangilaydi). uzumbot: WEBAPP_URL=https://uzumbot.duckdns.org,
  TUNNEL=none; menyu tugmasi ikkala admin chatida shu manzilga.
- **Gamebozor** (@Akkbozorbot) qo'shildi: `~/gamebozor`, port 127.0.0.1:8080, `gamebozor.service`
  (`MemoryMax=200M`), cron zaxira 04:00, yangilash `bash ~/gamebozor/deploy/update.sh`.
  Tafsilot gamebozor repo: `docs/suhbat-08-oracle-server.md`.
- Serverdagi repolarda `core.fileMode=false` (chmod +x pull'ni to'smasin).
- `update.sh`: `uzum_tariffs.json` ni pull'dan oldin repodagi holatiga qaytaradi (bot 60 s da yangilaydi).

## Yangilash
- uzumbot: `bash ~/taobao-uzum/uzumbot/server/linux/update.sh` (pull + pip + test + restart).
- choyxona: `cd ~/choyxona && git pull && (cd client && npm ci && npm run build) && (cd server && npm ci) && sudo systemctl restart choyxona`.
