#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# 오라클 서버(Ubuntu)에 8팀 서비스 설치·갱신 — 담당: 병윤
#   레포 맨 위 폴더에서:  bash deploy/setup.sh
#   다시 실행해도 됨 (코드·DB 갱신할 때도 이걸로)
#
#   하는 일
#     1) 8400 포트가 비어 있는지 확인 (다른 프로그램이 쓰면 멈춤)
#     2) 파이썬 가상환경 + 패키지 설치
#     3) 공유 DB(sql/hygiene.sql.gz) → data/hygiene.db (서버에 쌓인 신고는 그대로 남음)
#     4) 서버 안 방화벽(iptables)에 8400 열기 (오라클 우분투는 기본으로 막혀 있음)
#     5) systemd 서비스 team8-hygiene 등록 → 서버 재부팅해도 자동으로 켜짐
#   다른 프로그램(nginx 등)의 설정은 건드리지 않음
# ─────────────────────────────────────────────────────────────
set -euo pipefail

PORT="${PORT:-8400}"
SERVICE=team8-hygiene
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"

echo "== 1) 포트 $PORT 확인"
if ss -ltn | awk '{print $4}' | grep -qE "[:.]$PORT\$"; then
  if systemctl is-active --quiet "$SERVICE"; then
    echo "   우리 서비스($SERVICE)가 쓰고 있음 → 갱신 후 다시 시작"
  else
    echo "   ❌ 다른 프로그램이 $PORT 를 쓰고 있어요. PORT=다른번호 bash deploy/setup.sh 로 바꿔서 실행하세요."
    exit 1
  fi
fi

echo "== 2) 파이썬 가상환경"
PY="$(command -v python3.12 || command -v python3)"
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "파이썬 3.10 이상 필요"'
# 우분투는 venv 만드는 패키지가 따로 있음 (없으면 설치, 다른 프로그램은 다시 시작하지 않음)
if ! "$PY" -c 'import ensurepip' 2>/dev/null; then
  sudo DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get install -y -q "python3.$("$PY" -c 'import sys; print(sys.version_info[1])')-venv"
fi
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "== 3) 공유 DB 불러오기"
.venv/bin/python build/load_sql.py

echo "== 4) 서버 안 방화벽에 $PORT 열기"
if sudo iptables -C INPUT -p tcp --dport "$PORT" -j ACCEPT 2>/dev/null; then
  echo "   이미 열려 있음"
else
  # 오라클 우분투는 INPUT 맨 끝에 REJECT 가 있음 → 그 앞에 넣어야 효과가 있음
  LINE="$(sudo iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
  sudo iptables -I INPUT "${LINE:-1}" -p tcp --dport "$PORT" -j ACCEPT
  if command -v netfilter-persistent >/dev/null; then sudo netfilter-persistent save >/dev/null; fi
  echo "   열었음 (재부팅해도 유지)"
fi

echo "== 5) systemd 서비스 등록"
ENV_FILE=/etc/$SERVICE.env
[ -f "$ENV_FILE" ] || printf 'FRONTEND_DIR=%s/deploy/frontend\nDEMO_PASSWORD=\n' "$REPO" | sudo tee "$ENV_FILE" >/dev/null
sudo tee /etc/systemd/system/$SERVICE.service >/dev/null <<EOF
[Unit]
Description=8team hygiene service (frontend + API on port $PORT)
After=network.target

[Service]
User=$(whoami)
WorkingDirectory=$REPO
EnvironmentFile=$ENV_FILE
ExecStart=$REPO/.venv/bin/uvicorn deploy.server:app --host 0.0.0.0 --port $PORT --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now $SERVICE >/dev/null
sudo systemctl restart $SERVICE
sleep 2

echo "== 확인"
if curl -fsS -o /dev/null "http://127.0.0.1:$PORT/api/about" -u "x:$(sudo sed -n 's/^DEMO_PASSWORD=//p' "$ENV_FILE")"; then
  echo "   ✅ http://<서버IP>:$PORT 에서 동작 중 (API: /api/docs)"
else
  echo "   ❌ 응답 없음 → sudo journalctl -u $SERVICE -n 50 으로 로그 확인"
  exit 1
fi
echo "   ⚠️ 오라클 콘솔 보안 목록(Security List)에 TCP $PORT 수신 규칙이 있어야 밖에서 접속돼요"
