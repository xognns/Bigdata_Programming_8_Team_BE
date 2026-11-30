# Bigdata_Programming_8_Team_BE
빅데이터프로그래밍 8팀 백엔드 — 서울 음식점 위생 기록 조회 API

## 폴더 구조
```
├─ api.py              서버 입구 (라우터 묶기만)            병윤
├─ db.py               DB 경로·query() 공용 도구           병윤
├─ routers/            API (각자 자기 파일만 수정)
│   ├─ store.py        GET  /store/{관리번호}              병윤
│   ├─ search.py       GET  /search                        병윤
│   ├─ score_info.py   GET  /score-info  (점수 자세히 보기)  병윤
│   ├─ suggest.py      GET  /suggest                       준구
│   ├─ report.py       POST /report                       준구
│   ├─ kitchen.py      GET  /store/{관리번호}/kitchen      혜승
│   └─ about.py        GET  /about                        혜승
├─ build/              DB 만드는 스크립트
│   ├─ load_licenses.py  ⓪ 행안부 인허가 CSV → 서울 가게 명부   병윤
│   ├─ fetch_i2630.py    ⓪ 식약처 행정처분 공개 받기 (API 키)  병윤
│   ├─ foi_read.py       ① 구별 정보공개청구 엑셀 읽기          병윤
│   ├─ build_db.py       ② hygiene.db 만들기                   병윤
│   ├─ build_coords.py  ②-1 가게 좌표 → 위도·경도 (지도용)     병윤
│   ├─ classify5.py         위반 사유 분류 (build_db 가 사용)    병윤
│   ├─ match_disp_fn.py     주소·상호 다듬기 (공용)              병윤
│   ├─ load_good.py      ③ 좋은 기록 연결                       준혁
│   ├─ build_kitchen.py  ④ 샵인샵 주방키                        혜승
│   ├─ build_scores.py   ⑤ 점수·백분위 (가중치는 grade.py)   준혁
│   ├─ grade.py            점수 계산 규칙·가중치 (WEIGHTS)        준혁
│   ├─ export_sql.py     ⑥ DB → sql/hygiene.sql.gz (공유용)    병윤
│   └─ load_sql.py          sql/hygiene.sql.gz → DB (모두 사용)
├─ sql/hygiene.sql.gz  공유용 DB (SQL 을 gzip 압축, 병윤만 커밋)
└─ data/               ⚠️ 깃허브에 안 올라감 (원본·DB)
```

## 처음 세팅
```bash
git clone https://github.com/xognns/Bigdata_Programming_8_Team_BE.git
cd Bigdata_Programming_8_Team_BE
python -m venv .venv
source .venv/bin/activate          # 윈도우: .venv\Scripts\activate
pip install -r requirements.txt
```
```bash
python build/load_sql.py           # sql/hygiene.sql.gz → data/hygiene.db
```
`git pull`로 공유 SQL 파일이 바뀌면 위 명령을 다시 실행합니다.

## 서버 켜기
```bash
uvicorn api:app --reload --port 8000
```
브라우저에서 http://127.0.0.1:8000/docs → 모든 API를 버튼으로 테스트할 수 있음

## DB 직접 만들기 (병윤 / 필요할 때만)
`data/` 에 원본을 넣고, **data 폴더 안에서** 순서대로 실행
```
data/
├─ 식품_일반음식점.csv, 식품_휴게음식점.csv   행안부 인허가 (LOCALDATA)
├─ i2630.json                                 식약처 행정처분 공개 (fetch_i2630.py 또는 드라이브)
├─ foi/강동구.xls ... foi/성북구/              구별 정보공개청구 (파일 이름 = 구 이름)
└─ good/위생등급.xlsx, 모범음식점.xlsx         좋은 기록
```
```bash
cd data
python ../build/load_licenses.py                     # ⓪ seoul_licenses.pkl
python ../build/foi_read.py foi/강동구.xls            # ① 구마다 한 번씩 (성북구는 foi/성북구 폴더째)
python ../build/build_db.py                          # ② hygiene.db 새로 만들기
python ../build/build_coords.py                      # ②-1 stores.lat·lng (행안부 좌표 EPSG:5174 → 위도·경도)
python ../build/load_good.py                         # ③
python ../build/build_kitchen.py                     # ④
python ../build/build_scores.py                      # ⑤ (설문 후)
cd ..
python build/export_sql.py                           # ⑥ 공유용 sql/hygiene.sql.gz 갱신 → 커밋
```
⚠️ ②를 다시 돌리면 DB가 새로 만들어지므로 ③④⑤⑥도 다시 돌려야 함

공유 파일은 DB를 SQL로 내보내 gzip으로 압축한 것입니다. `violations.원문`은 제외되고, 오류 신고(`reports`)는 포함됩니다. `load_sql.py`는 내 컴퓨터에만 있던 신고를 지우지 않고 새 DB에 다시 넣습니다.
**`sql/hygiene.sql.gz`는 병윤만 커밋합니다.** 다른 담당자는 스크립트만 PR로 올리고, 병윤이 DB를 다시 만들어 공유 파일을 갱신합니다.

## DB 표
| 표 | 내용 | 만드는 파일 |
|---|---|---|
| stores | 서울 일반·휴게음식점 명부 (기준 번호 = **관리번호**, 주방키 = 샵인샵, lat·lng = 지도 좌표) | build_db / build_coords / build_kitchen |
| violations | 나쁜 기록 (처분일, 처분, 소분류, 위생, 출처, 원문) | build_db |
| license_map | 인허가번호 ↔ 관리번호 연결표 | build_db |
| coverage | 서비스 14개 구별 자료 범위 (전체 / 과태료 미제공 / 영업정지 이상만) | build_db |
| good_records | 좋은 기록 (위생등급·모범음식점) | load_good |
| scores | 가게별 점수·백분위 (관리번호, 점수, 백분위) | build_scores (준혁) |
| score_evaluated | 점수 계산을 완료한 가게 목록 | build_scores (준혁) |
| reports | 오류 신고 (관리번호, 종류, 내용, 신고시각) | routers/report.py (준구) |

검색 결과와 가게 상세의 `scoreStatus`는 다음 값을 사용합니다.

| 값 | 의미 |
|---|---|
| `AVAILABLE` | 점수 계산 결과가 있음 |
| `NO_SCORABLE_RECORD` | 자료범위가 전체이고 점수 대상 기록이 없음 |
| `INSUFFICIENT_COVERAGE` | 자료범위가 전체가 아니고 점수 대상 기록이 없음 |
| `DATA_NOT_READY` | 점수 계산이 완료되지 않았거나 해당 가게가 계산 대상에 포함되지 않음 |

`NO_SCORABLE_RECORD`는 위반 기록이 전혀 없거나 현재 위생 상태가 양호하다는 뜻이 아닙니다. 점수에서 제외된 기록은 상세에서 별도로 제공합니다. 기존 공유 DB에는 계산 완료 정보가 없을 수 있으므로 병윤이 `build/build_scores.py`를 다시 실행해 공유 SQL을 갱신해야 합니다. DB를 새로 만들거나 점수 산정에 사용하는 자료를 변경한 뒤에도 점수를 다시 계산합니다.

## 팀 약속
- 가게 = **관리번호**. 구청·식약처 자료의 인허가번호는 `license_map` 으로 관리번호로 바꿔서 연결
- 날짜 `YYYY-MM-DD`, 구 이름은 `강동구` 처럼 '구'까지
- 서비스는 coverage 의 14개 구, 처분일 `2024-01-01` 이후만 (`db.START`)
- 위생 관련 기록만 (`violations.위생 = 1`)
- 레포는 **private 유지** (공유 DB에 구청 정보공개청구 자료가 들어 있음)
- **API로 절대 내보내지 않음**: `violations.원문`, 대표자, 사업자등록번호
- SQL 값은 꼭 `?` 로 (`query('... WHERE 구 = ?', (gu,))`)
- DB 경로는 `db.py` 에서만
- `api.py`는 병윤만 수정. 나머지 담당자는 기능별 함수 파일을 작성하고 `api.py`에서 불러옴
- 검색 API는 병윤, 검색어 추천과 오류 신고 API는 준구 담당
- 점수 계산은 준혁이 가중치 합(선행연구 3개 5점 + 나머지 설문 평균 → 민맥스 1~10, 11-30 팀 결정)과 반복 위반 ×2를 적용하고, 백분위·평균 비교는 서비스 14개 구에서 점수가 산출된 모든 가게끼리 계산 (11-29 팀 결정)
- 응답 JSON 형식을 바꾸면 태훈형에게 먼저 공유

## 작업 방법 (브랜치 → PR)
```
main      최종본 (발표·배포용)          ← develop 이 안정되면 태훈형이 합침
develop   개발 중 합치는 곳              ← 각자 PR 은 여기로
feature/* 각자 작업 브랜치
```
```bash
git checkout develop && git pull
git checkout -b feature/기능이름     # 예: feature/search
# 작업 → 커밋
git push origin feature/기능이름
```
깃허브에서 Pull Request (**base: develop** ← compare: feature/기능이름) → **작성자가 직접 확인하고 머지**
(PR 은 나중에 무엇이 언제 바뀌었는지 찾고 되돌리기 쉽게 남기는 기록)
⚠️ main·develop 에 직접 push 하지 않기 (무료 private 레포라 설정으로 막을 수 없어서 약속으로 지킴)

머지 전 스스로 확인
- [ ] 내 파일만 고쳤나
- [ ] DB·엑셀·CSV·PKL·정보공개청구 자료·키가 포함되지 않았나 (`git status`로 확인, 공유용 `sql/hygiene.sql.gz`는 병윤만 커밋)
- [ ] 원문·대표자를 내보내지 않나
