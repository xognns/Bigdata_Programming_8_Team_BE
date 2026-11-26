# 빅데프 8팀 백엔드 가이드

백엔드 개발과 협업을 위한 가이드입니다.

**백엔드 저장소:** [Bigdata_Programming_8_Team_BE](https://github.com/xognns/Bigdata_Programming_8_Team_BE)  
**기술 스택:** Python 3.12 · FastAPI · SQLite · 배포 환경 미정

[기준 문서](#기준-문서) · [시작하기](#시작하기) · [브랜치와-pr](#브랜치와-pr) · [커밋](#커밋) · [데이터와-api](#데이터와-api) · [테스트](#테스트)

## 기준 문서

- [프로젝트 소개](https://app.notion.com/p/41aad4bb31e9803a818ff3af66c6b33d): 서비스 목표와 기획 배경
- [요구 사항 명세](https://app.notion.com/p/41aad4bb31e9806da145f22e5444ff7f): 기능 요구사항
- [정책정의서](https://app.notion.com/p/423ad4bb31e9808997c8d9c779bbfe46): 서비스 조건과 데이터 처리 정책
- [RestAPI 설계](https://app.notion.com/p/41aad4bb31e980cdb777f8179b8514ee): API 명세와 담당자
- [백엔드 PR 목록](https://github.com/xognns/Bigdata_Programming_8_Team_BE/pulls): 구현 변경 사항과 리뷰

작업 전에 관련 노션 문서와 PR, 현재 코드를 확인합니다. 문서와 구현이 다르거나 명세가 불명확하면 팀과 확인합니다.

## 시작하기

1. Git과 Python 3.12를 준비합니다. 구체적인 설치 방법은 저장소 README와 관련 PR에서 확인합니다. Python 가상 환경(`venv`)을 사용하고 의존성은 `pip`과 `requirements.txt`로 관리합니다.
2. 백엔드 저장소를 클론하고 저장소 루트로 이동합니다.

   ```bash
   git clone https://github.com/xognns/Bigdata_Programming_8_Team_BE.git
   cd Bigdata_Programming_8_Team_BE
   ```

3. 원격 브랜치를 확인하고 `develop`으로 이동합니다.

   ```bash
   git fetch origin
   git switch develop
   git pull --ff-only origin develop
   ```

4. 노션 RestAPI 설계에서 담당자와 최신 요구사항을 확인한 뒤 기능 브랜치를 만듭니다. 기능의 상세 내용이나 개발을 맡을 사람이 정해지지 않았다면 팀에서 먼저 확인합니다.
5. 개발 환경, 환경변수, 실행·테스트 명령은 저장소의 최신 README와 관련 PR을 확인합니다.

## 브랜치와 PR

| 브랜치 | 용도 |
| --- | --- |
| `main` | 안정적으로 동작하는 버전. 통합 검증 후 `develop`에서 PR로 반영합니다. |
| `develop` | 팀원들의 작업을 통합하는 브랜치. 기능 브랜치의 PR 대상입니다. |
| `feature/작업명` | 새로운 기능 개발 |
| `fix/작업명` | 일반 버그 수정 |
| `refactor/작업명` | 동작을 유지하면서 구조 개선 |
| `hotfix/작업명` | 배포된 버전의 긴급 수정. `main`에서 만들고 수정 내용을 `main`과 `develop`에 모두 반영합니다. |

기능별 작업은 `develop`에서 시작하며, 기능 하나당 브랜치와 PR 하나를 사용합니다. 해당 기능에 필요한 코드·테스트·문서 변경은 함께 포함합니다. 이름은 영어 소문자와 하이픈을 권장합니다. 이슈는 사용하지 않습니다.

```bash
git switch develop
git pull --ff-only origin develop
git switch -c feature/store-search
```

작업이 끝나면 변경 사항을 확인하고 테스트한 뒤 브랜치를 원격에 올려 `develop`으로 PR을 만듭니다. **PR 작성자가 변경 사항과 테스트 결과를 직접 검토한 뒤 병합합니다.** `main`과 `develop`에 직접 push하지 않고 PR로 반영합니다. `main` 대상 PR은 일반적으로 `develop`에서 보냅니다. 긴급 수정은 `hotfix`에서 보내고 `develop`에도 반영합니다.

### PR에 적을 내용

PR 본문은 저장소의 [PR 템플릿](.github/pull_request_template.md)을 사용합니다. 예시는 실제 작업 내용과 검증 결과로 바꿉니다.

실제로 확인한 항목만 완료로 표시합니다. 기능의 사용 방법이나 API 계약이 바뀌면 관련 문서와 프론트엔드 담당자에게도 변경 내용을 전달합니다.

## 커밋

커밋 메시지는 다음 말머리와 한글 설명을 사용합니다.

```text
[FEAT] 기능 추가
[FIX] 오류 수정
[REFACTOR] 코드 구조 개선
[DOCS] 문서 수정
[CHORE] 설정 및 기타 작업
```

커밋 전 `git status`와 `git diff`로 포함할 파일을 확인합니다. 비밀번호, API 키, 개인별 환경 파일이나 불필요한 생성 결과물이 포함되지 않도록 합니다.

## 데이터와 API

데이터 정책과 요구사항, API 명세, 프론트엔드 연동 내용은 위의 **기준 문서**에 연결된 노션을 확인합니다. 구현 변경 사항과 DB 설정·실행 방법은 관련 PR과 저장소 README도 함께 확인합니다.

`api.py`는 공병윤이 수정하고 각 담당자는 기능별 함수 파일을 작성합니다. API 응답 JSON 형식을 변경하기 전 프론트엔드 담당 경태훈에게 공유합니다.

외부 데이터를 사용할 때는 출처와 이용 조건을 확인하고, 수집 실패나 누락을 정상 결과와 구분할 수 있도록 설계합니다. 공개 데이터라도 서비스에서 저장·표시할 범위는 팀 기획과 제공 조건을 확인합니다.

`hygiene.db`, CSV·엑셀·PKL 원본, 정보공개청구 원본 자료와 API 키는 Git에 올리지 않습니다. DB는 `sql/hygiene.sql.gz`로 공유하며 이 파일은 공병윤만 갱신·커밋합니다. 저장소는 비공개로 유지합니다. 환경변수가 필요하면 실제 값은 개인 환경에 두고, 공유 가능한 변수 이름과 설정 방법을 예시 파일이나 문서로 안내합니다.

## 테스트

기능을 구현할 때 정상 동작과 주요 오류·경계 조건을 확인하고, PR에 실제 실행한 방법과 결과, 확인하지 못한 범위를 적습니다.

FastAPI 엔드포인트와 데이터 처리 로직은 `pytest`로 자동 테스트를 작성하고, API 변경 시 필요하면 `/docs` 또는 HTTP 클라이언트로 실제 요청·응답도 확인합니다. 데이터 처리 테스트는 실제 데이터와 분리된 임시 SQLite DB를 사용합니다. PR과 `develop` push에 자동 테스트를 실행합니다.

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

## 코드 스타일

Python 코드는 PEP 8을 따릅니다.
