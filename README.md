# 빅데이터프로그래밍 8팀 프론트엔드

서울 음식점 위생 기록 서비스의 프론트엔드입니다. 현재 화면 구현을 위한 초기 개발 환경이 마련되어 있습니다.

## 실행

Node.js 24 LTS와 npm을 준비한 뒤 저장소에서 실행합니다.

```bash
npm ci
npm run dev
```

터미널에 표시되는 로컬 주소를 브라우저에서 엽니다. `npm run build`로 타입 검사와 프로덕션 빌드를, `npm run lint`로 정적 검사를 실행합니다.

## 백엔드 연결

개발 서버에서 `/api`로 시작하는 요청은 접두사를 제거하고 `http://127.0.0.1:8000`으로 전달합니다. 예를 들어 `/api/score-info`는 백엔드의 `/score-info`로 전달됩니다. 백엔드 실행 방법은 [백엔드 저장소](https://github.com/xognns/Bigdata_Programming_8_Team_BE)를 참고하세요. 다른 주소를 사용할 때는 `.env.example`을 `.env.local`로 복사해 수정합니다. 이 프록시는 Vite 개발 서버에만 적용되며 배포 환경의 API 경로는 별도로 설정해야 합니다.

## 협업 및 디자인

- 기능 브랜치는 `develop`에서 만들고 PR로 `develop`에 병합합니다. 예: `feature/search`, `fix/header`.
- [Figma 디자인](https://www.figma.com/design/UuJe8Yvo6fhpeO5OK3D4xn?node-id=95-63), [화면구조도](https://app.notion.com/p/41aad4bb31e980afbdcef7777091dd5c), [API 설계](https://app.notion.com/p/41aad4bb31e980cdb777f8179b8514ee)를 기준으로 작업합니다.
- Figma의 지도와 점수 등은 예시입니다. 노션 API 설계는 네이버 지도를 사용하도록 명시합니다.
- 화면 상태, API, 지도 설정 및 검증 항목은 [구현 준비 문서](docs/frontend-preparation.md)를 참고합니다.
