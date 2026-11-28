# ─────────────────────────────────────────────────────────────
# API 서버 입구 — 담당: 병윤
#   각자 routers/ 폴더에 자기 파일을 만들고, 여기서는 붙이기만 한다.
#   → 이 파일은 거의 안 바뀜. 각자 자기 파일만 고치니까 PR 충돌이 안 남.
#
# 실행 (이 폴더에서):  uvicorn api:app --reload --port 8000
# 확인:  브라우저에서 http://127.0.0.1:8000/docs  → 모든 API를 버튼으로 테스트
# ─────────────────────────────────────────────────────────────
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import search, suggest, store, kitchen, about, report, score_info

app = FastAPI(title='서울 음식점 위생 기록 API (8팀)')

# 프론트(태훈형)가 다른 주소·포트에서 이 서버를 부를 수 있게 허용 (개발 중이라 전체 허용, 배포 때 주소 좁히기)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['GET', 'POST'], allow_headers=['*'])

for r in (search, suggest, store, kitchen, about, report, score_info):
    app.include_router(r.router)
