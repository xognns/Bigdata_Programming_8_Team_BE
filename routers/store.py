# ─────────────────────────────────────────────────────────────
# 가게 상세 API — 담당: 병윤
#   GET /store/{관리번호}
#   기본정보 + 자료 범위 + 점수 + 위반 기록 + 좋은 기록을 한 번에 돌려준다.
#   (같은 주방 상호는 혜승의 /store/{관리번호}/kitchen 에서 따로 받음)
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException
from db import query, has_table, START

router = APIRouter(tags=['가게 상세 (병윤)'])


@router.get('/store/{store_id}')       # 주소 안의 변수 이름은 영어만 가능 (한글이면 404)
def store(store_id: str):
    # 1) 기본정보 + 이 구의 자료 범위 (coverage 에 없는 구 = 서비스 지역 아님)
    info = query('''
        SELECT s.관리번호, s.사업장명 AS 상호, s.업태, s.구, s.도로명주소, s.지번주소, s.영업상태,
               c.자료범위, c.설명 AS 자료설명
        FROM stores s JOIN coverage c ON c.구 = s.구
        WHERE s.관리번호 = ?''', (store_id,))
    if not info:
        raise HTTPException(404, '해당 상호가 없습니다.')

    # 2) 위반 기록: 위생 관련 + 2024-01-01 이후, 최근 순
    #    차수 = 같은 사유로 몇 번째 걸렸는지 (처분일 순서)
    #    ⚠️ 원문(위반내용 원문)은 절대 내보내지 않음 (개인정보가 섞일 수 있음)
    records = query('''
        SELECT 처분일, 처분, 소분류 AS 사유, 출처,
               ROW_NUMBER() OVER (PARTITION BY 소분류 ORDER BY 처분일) AS 차수
        FROM violations
        WHERE 관리번호 = ? AND 위생 = 1 AND 처분일 >= ?
        ORDER BY 처분일 DESC''', (store_id, START))

    # 3) 점수: 준혁의 scores 표 (설문 끝나고 생김). 아직 없거나 기록이 없으면 None
    score = None
    if records and has_table('scores'):
        s = query('SELECT 점수, 백분위 FROM scores WHERE 관리번호 = ?', (store_id,))
        score = s[0] if s else None

    # 4) 좋은 기록의 지정일·만료일을 제공한다. 만료일이 없으면 유효로 처리한다.
    good = query('''
        SELECT 종류, 등급, 지정일, 만료일,
               (만료일 IS NULL OR 만료일 >= date('now')) AS 유효
        FROM good_records WHERE 관리번호 = ?''', (store_id,))

    return {
        '가게': info[0],
        '점수': score,                                    # {'점수': 8.5, '백분위': 92} 또는 None
        '이력': '있음' if records else '이력 없음',
        '위반기록': records,
        '좋은기록': good,
        '안내': '기록 없음은 위반 없음이나 현재 위생 상태가 양호하다는 뜻이 아닙니다. '
                '점수는 확보된 과거 기록으로 계산한 참고 정보입니다.',
    }
