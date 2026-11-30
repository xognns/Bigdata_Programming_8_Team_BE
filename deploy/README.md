# 오라클 서버 배포 (포트 8400)

프론트와 백엔드를 **포트 하나(8400)** 로 같이 띄운다. uvicorn 하나만 쓰고, 서버의 다른 프로그램(nginx 등)은 건드리지 않는다.

```
http://서버IP:8400/          → 프론트 (npm run build 결과)
http://서버IP:8400/api/...   → 백엔드 API (예: /api/search?gu=강동구&q=김밥, 문서: /api/docs)
```

## 처음 한 번

1. **오라클 콘솔** (계정 주인): VCN → Security List → Ingress Rule 추가
   - Source `0.0.0.0/0`, TCP, Destination Port `8400`
2. **코드 올리기** (병윤 맥에서, 레포 맨 위 폴더): 서버에 깃허브 키를 두지 않도록 rsync 로 복사
   ```bash
   rsync -az --delete --exclude .git --exclude .venv --exclude data --exclude deploy/frontend --exclude frontend --exclude __pycache__ ./ ubuntu@서버IP:~/team8-hygiene/
   ```
3. **프론트 빌드 올리기** (이 레포의 `frontend/` 를 빌드한 `dist` 폴더, API 주소는 같은 서버의 `/api`)
   ```bash
   cd frontend
   cp .env.example .env.local        # VITE_NAVER_MAP_CLIENT_ID 에 네이버 지도 Client ID 입력 (깃허브에 안 올라감)
   npm ci && npm run build
   rsync -az --delete dist/ ubuntu@서버IP:~/team8-hygiene/deploy/frontend/
   cd ..
   ```
4. **서버에서 설치**
   ```bash
   ssh ubuntu@서버IP
   cd ~/team8-hygiene && bash deploy/setup.sh
   ```
   → `✅ http://<서버IP>:8400 에서 동작 중` 이 나오면 끝

## 갱신 (코드나 공유 DB 가 바뀌었을 때)

위 2번(필요하면 3번) → 4번 다시 실행. 서버에 쌓인 오류 신고는 그대로 남는다.

## 비밀번호 걸기 (선택)

서버의 `/etc/team8-hygiene.env` 에서 `DEMO_PASSWORD=원하는비번` 으로 바꾸고
`sudo systemctl restart team8-hygiene` → 접속할 때 브라우저 로그인 창이 뜬다 (아이디는 아무거나).

## 자주 쓰는 명령

| 하고 싶은 것 | 명령 |
|---|---|
| 상태 보기 | `sudo systemctl status team8-hygiene` |
| 로그 보기 | `sudo journalctl -u team8-hygiene -n 50` |
| 다시 시작 | `sudo systemctl restart team8-hygiene` |
| 끄기 (발표 끝나고) | `sudo systemctl disable --now team8-hygiene` |
| 서버에 쌓인 신고 가져오기 | `scp ubuntu@서버IP:~/team8-hygiene/data/hygiene.db data/hygiene.db` 후 `python build/export_sql.py` |

## 주의

- 공개 주소라 가게별 위반 기록(정보공개청구 자료 가공본)이 인터넷에 열린다. 시연 기간에만 켜거나 비밀번호를 걸 것
- http 라서 브라우저 "내 위치" 기능은 동작하지 않는다 (https 필요)
- 네이버 지도: 웹 서비스 URL 에 `http://서버IP:8400` 등록
