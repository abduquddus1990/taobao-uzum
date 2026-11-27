#!/usr/bin/env bash
# Serverdagi botni GitHub'dagi oxirgi versiyaga yangilash:  bash ~/taobao-uzum/uzumbot/server/linux/update.sh
set -euo pipefail
cd "$(dirname "$0")/../.."                    # uzumbot/
git -C .. pull --ff-only
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m unittest discover -s tests -t . 2>&1 | tail -3
sudo systemctl restart uzumbot
sleep 5
systemctl --no-pager --lines=5 status uzumbot
