#!/usr/bin/env bash
# Oracle Security List'da 80 va 443 ochilgandan keyin BIR MARTA ishga tushiring:
#   bash ~/taobao-uzum/uzumbot/server/linux/enable-ssl.sh
# Natija: https://uzumbot, choyxona va gamebozor.duckdns.org (Let's Encrypt, avtomatik yangilanadi),
# uzumbot Mini App'i vaqtinchalik cloudflared o'rniga doimiy domenga o'tadi.
set -euo pipefail
DOMAINS=(uzumbot.duckdns.org choyxona.duckdns.org gamebozor.duckdns.org)
ENV=~/taobao-uzum/uzumbot/.env

for d in "${DOMAINS[@]}"; do
  # Oracle ichidan o'z domeniga ulanish port ochiq bo'lsa ham ishlamasligi mumkin — faqat ogohlantiramiz,
  # aniq javobni certbot beradi (Let's Encrypt tashqaridan tekshiradi)
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "http://$d/" || true)
  [ "$code" = "000" ] && echo "⚠️ http://$d serverning o'zidan ochilmadi — Security List'da 80/443 ochiqligini tekshiring."
done

for d in "${DOMAINS[@]}"; do
  sudo certbot --nginx --non-interactive --agree-tos --register-unsafely-without-email --redirect -d "$d"
done

# uzumbot: doimiy HTTPS manzil, tunnel kerak emas
sed -i -E 's#^WEBAPP_URL=.*#WEBAPP_URL=https://uzumbot.duckdns.org#; s#^TUNNEL=.*#TUNNEL=none#' "$ENV"
sudo systemctl restart uzumbot choyxona gamebozor
sleep 8
for d in "${DOMAINS[@]}"; do
  printf '%s -> ' "https://$d"; curl -s -o /dev/null -w "HTTP %{http_code}\n" --max-time 15 "https://$d/"
done
systemctl list-timers certbot.timer --no-pager | head -2
echo "✅ Tayyor. Sertifikatlar certbot.timer orqali o'zi yangilanadi."
