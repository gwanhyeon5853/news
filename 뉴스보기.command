#!/bin/bash
# 더블클릭하면 뉴스 레이더를 켜고 브라우저를 엽니다.
cd "$(dirname "$0")" || exit 1
PORT=8787

# 이미 켜져 있으면 브라우저만 열기
if curl -s -m 1 "http://127.0.0.1:$PORT/api/ping" | grep -q newsradar; then
  open "http://localhost:$PORT"
  exit 0
fi

# 처음 한 번만: 전용 파이썬 환경과 AI 라이브러리 준비
if [ ! -x .venv/bin/python ]; then
  echo "처음 실행 준비 중입니다 (1분 정도 걸릴 수 있어요)..."
  python3 -m venv .venv || { echo "python3가 필요합니다."; read -r; exit 1; }
fi
if ! .venv/bin/python -c "import anthropic, certifi" 2>/dev/null; then
  .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt \
    || echo "AI 라이브러리 설치에 실패했습니다. 뉴스 기능만 사용합니다."
fi

exec .venv/bin/python server.py --port "$PORT" --open
