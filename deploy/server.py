# ─────────────────────────────────────────────────────────────
# 배포용 서버 — 담당: 병윤
#   포트 하나(8400)로 프론트와 백엔드를 같이 띄운다. nginx 없이 uvicorn 하나만 씀
#   (같은 서버의 다른 프로그램 설정은 건드리지 않음)
#
#   http://서버:8400/          → 프론트 빌드 파일 (FRONTEND_DIR, 기본 deploy/frontend)
#   http://서버:8400/api/...   → 백엔드 API (api.py 그대로, 예: /api/search?gu=…)
#   → 프론트와 API 주소가 같아서 CORS·https 혼합 차단 문제가 없음
#
#   실행 (레포 맨 위 폴더에서):  uvicorn deploy.server:app --host 0.0.0.0 --port 8400
#
#   환경변수
#     FRONTEND_DIR   프론트 빌드 폴더 (npm run build 결과 dist). 없으면 API 만 뜸
#     DEMO_PASSWORD  넣으면 접속할 때 아이디·비밀번호 창이 뜸 (아이디 아무거나, 비밀번호 = 이 값)
#                    시연 기간에만 공개하고 싶을 때 사용. 비우면 누구나 접속
# ─────────────────────────────────────────────────────────────
import base64
import os
import secrets
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, Response

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                      # api.py, db.py 를 불러오기 위해
from api import app as api_app                     # noqa: E402

FRONTEND_DIR = Path(os.environ.get('FRONTEND_DIR', ROOT / 'deploy' / 'frontend'))
DEMO_PASSWORD = os.environ.get('DEMO_PASSWORD', '')

app = FastAPI(title='8팀 음식점 위생 서비스 (배포)', docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware('http')
async def basic_auth(request: Request, call_next):
    """DEMO_PASSWORD 가 있으면 모든 요청에 비밀번호를 받음 (브라우저 기본 로그인 창)"""
    if DEMO_PASSWORD:
        ok = False
        header = request.headers.get('authorization', '')
        if header.startswith('Basic '):
            try:
                _, _, password = base64.b64decode(header[6:]).decode('utf-8').partition(':')
                ok = secrets.compare_digest(password, DEMO_PASSWORD)
            except (ValueError, UnicodeDecodeError):
                ok = False
        if not ok:
            return Response(status_code=401, headers={'WWW-Authenticate': 'Basic realm="8team demo"'})
    return await call_next(request)


app.mount('/api', api_app)                         # 백엔드: /api/search, /api/store/{id}, /api/docs …


@app.get('/{path:path}', include_in_schema=False)
def frontend(path: str):
    """프론트 파일을 돌려줌. 없는 주소(프론트 화면 주소)는 index.html → 프론트 라우터가 처리"""
    index = FRONTEND_DIR / 'index.html'
    if not index.exists():
        return Response('프론트 빌드 파일이 없습니다. FRONTEND_DIR 에 npm run build 결과(dist)를 넣어 주세요. '
                        'API 는 /api/docs 에서 확인할 수 있습니다.', status_code=503,
                        media_type='text/plain; charset=utf-8')
    file = (FRONTEND_DIR / path).resolve()
    if path and file.is_file() and FRONTEND_DIR.resolve() in file.parents:   # 폴더 밖 파일은 못 읽게
        return FileResponse(file)
    return FileResponse(index)
