# 안심주방 프론트엔드 (빅데이터프로그래밍 8팀) — 담당: 경태훈

서울 음식점 위생 기록 조회 서비스 「안심주방」의 화면입니다. React + TypeScript + Vite, 지도는 네이버 지도.
원래 `Bigdata_Programming_8_Team_FE` 저장소에서 개발했고, 제출을 위해 커밋 기록과 함께 이 저장소의 `frontend/` 폴더로 합쳤습니다. 명령은 모두 `frontend/` 폴더에서 실행합니다.

## 개발 환경과 실행

- Node.js 24 LTS를 사용합니다. 검증한 버전은 Node.js 24.14.1, npm 11.11.0입니다.
- 패키지 관리자는 **npm**을 사용합니다. 저장소의 `package-lock.json`으로 의존성 버전을 관리하므로 설치와 실행에 npm을 사용해 주세요. Yarn 설정과 잠금 파일은 제공하지 않습니다.

`frontend/` 폴더에서 다음 명령을 실행합니다.

```bash
node --version       # Node.js 버전 확인
npm --version        # npm 버전 확인
npm ci               # 잠금 파일 기준 의존성 설치
npm run dev          # 개발 서버 실행
```

터미널에 표시되는 로컬 주소를 브라우저에서 엽니다. 프로덕션 빌드와 정적 검사는 다음 명령으로 실행합니다.

```bash
npm run build        # 타입 검사 및 프로덕션 빌드 (dist/)
npm run preview      # 빌드 결과 로컬 미리보기
npm run lint         # 정적 검사
```

`npm run preview`는 먼저 빌드한 결과를 보여줍니다. 개발 서버의 API 프록시는 미리보기 서버에 적용되지 않습니다.

브라우저 테스트는 최초 한 번 `npx playwright install chromium`을 실행한 뒤 `npm run test:e2e`로 실행합니다. 기본 테스트는 API 응답을 모의 처리합니다. 로컬 백엔드와 공유 DB를 실행한 뒤 `RUN_BACKEND_E2E=1` 환경변수를 설정하면 실제 API 통합 테스트도 실행합니다.

## 백엔드 연결

개발 서버에서 `/api`로 시작하는 요청은 접두사를 제거하고 `http://127.0.0.1:8000`으로 전달합니다. 예를 들어 `/api/score-info`는 백엔드의 `/score-info`로 전달됩니다. 백엔드 실행 방법은 [저장소 맨 위 README](../README.md)를 참고하세요. 다른 주소를 사용할 때는 `.env.example`을 `.env.local`로 복사해 수정합니다. 이 프록시는 Vite 개발 서버에만 적용되며 배포 환경의 API 경로는 별도로 설정해야 합니다.

## 협업 및 디자인

- 글꼴은 `@fontsource-variable/noto-sans-kr` 패키지로 자체 제공하며, SIL Open Font License 1.1이 적용됩니다. 라이선스 전문은 `public/licenses/noto-sans-kr-OFL.txt`에서 확인할 수 있습니다.

- `main`을 통합 기준으로 두고 작업 목적별 브랜치를 만들어 PR로 병합합니다. 예: `feat/store-search`(기능), `design/search-ui`(디자인), `fix/search-error`(버그), `build/deploy`(빌드·배포), `docs/pr-template`(문서).
- 전환 전 `develop`에 반영된 초기 설정이 현재 `main`에는 없으므로, `main` 기준의 새 작업을 시작하기 전에 별도 PR로 초기 설정을 반영해야 합니다. 진행 중인 검색 작업은 기존 `develop` 기반을 유지합니다.
- [Figma 디자인](https://www.figma.com/design/UuJe8Yvo6fhpeO5OK3D4xn?node-id=95-63), [화면구조도](https://app.notion.com/p/41aad4bb31e980afbdcef7777091dd5c), [API 설계](https://app.notion.com/p/41aad4bb31e980cdb777f8179b8514ee)를 기준으로 작업합니다.
- Figma의 지도와 점수 등은 예시입니다. 노션 API 설계는 네이버 지도를 사용하도록 명시합니다.
- 화면 상태, API, 지도 설정 및 검증 항목은 [구현 준비 문서](docs/frontend-preparation.md)를 참고합니다.

## 네이버 지도 설정

네이버 클라우드 Maps 애플리케이션에서 Web Dynamic Map과 사용할 서비스 URL을 등록한 뒤 `.env.local`에 `VITE_NAVER_MAP_CLIENT_ID`를 설정하고 개발 서버를 재시작합니다. Client Secret은 프론트엔드에 넣지 않습니다. 키가 없거나 인증에 실패해도 검색 목록은 사용할 수 있습니다. 지도 설정은 [네이버 지도 공식 안내](https://navermaps.github.io/maps.js.ncp/docs/tutorial-1-Getting-Client-ID.html)를 참고하세요.
