# ─────────────────────────────────────────────────────────────
# 같은 주방(샵인샵) 상호 API — 담당: 혜승  (노션 STORE-002)
#   GET /store/{관리번호}/kitchen
#
# 정해진 규칙 (정책 POL-SHP-01~03, 요구사항 DTL-004, MAP-002)
#   - 샵인샵 = 도로명주소가 '호수'까지 완전히 같은 가게 (stores.주방키 가 같음, build/build_kitchen.py 가 채움)
#   - status 로 세 경우를 구분 (화면에서 '판정 제외'와 '관계 상호 없음'을 따로 보여줘야 함)
#       shared   : 샵인샵 → stores 에 같은 주방의 다른 상호(영업 중)
#       none     : 판정했지만 같은 주방의 다른 브랜드 없음 → stores = []
#       excluded : 판정 제외 (주소에 호수가 없거나 영업 중이 아님) → stores = []
#   - exclusionReason: MISSING_UNIT / NOT_OPERATING, 제외가 아니면 null
#   - ⚠️ 관계 상호의 위반 기록은 점수에 넣지 않음. 표시만
#   - 위반 기록은 위생 = 1, 처분일 >= db.START, 최근 순
#   - ⚠️ 원문은 내보내지 않음
#   - 서비스 14개 구(coverage)에 없는 가게면 404 (가게 상세 API 와 같음)
#   - 응답 키는 영어 camelCase (가게 상세 API 와 같은 형식), 값은 한글 그대로
# ─────────────────────────────────────────────────────────────
import re

from fastapi import APIRouter, HTTPException
from db import query, START

router = APIRouter(tags=['샵인샵 (혜승)'])

# build/build_kitchen.py 의 호수 판단과 같은 규칙 ('2호선', '1호관', '3호동'은 호수가 아님)
UNIT = re.compile(r'\d+호(?![선관동])')

MESSAGE = {
    'shared': '같은 주소(호수까지)에서 영업 중인 다른 상호입니다. '
              '이 상호들의 위반 기록은 선택한 가게의 점수에 반영되지 않습니다.',
    'none': '같은 주소(호수까지)에서 영업 중인 다른 상호가 확인되지 않았습니다.',
    'excluded': '주소에 호수 정보가 없어 같은 공간을 쓰는 상호인지 판단할 수 없습니다.',
    'closed': '영업 중이 아닌 가게는 같은 공간을 쓰는 상호를 판단하지 않습니다.',
}


@router.get('/store/{store_id}/kitchen')
def kitchen(store_id: str):
    """응답 예:
    {'status': 'shared', 'message': '...',
     'stores': [{'storeId': '...', 'name': '△△버거', 'roadAddress': '...',
                 'violations': [{'date': '2025-03-02', 'action': '과태료',
                                 'reason': '건강진단 미실시', 'source': '정보공개청구'}]}]}"""
    me = query('''
        SELECT s.도로명주소 AS address, s.영업상태 AS status, s.주방키 AS kitchenKey
        FROM stores s JOIN coverage c ON c.구 = s.구
        WHERE s.관리번호 = ?''', (store_id,))
    if not me:
        raise HTTPException(404, '해당 상호가 없습니다.')
    me = me[0]

    if me['kitchenKey'] is None:
        if me['status'] != '영업/정상':
            return {'status': 'excluded', 'message': MESSAGE['closed'], 'stores': [],
                    'exclusionReason': 'NOT_OPERATING'}
        if not UNIT.search(me['address'] or ''):
            return {'status': 'excluded', 'message': MESSAGE['excluded'], 'stores': [],
                    'exclusionReason': 'MISSING_UNIT'}
        return {'status': 'none', 'message': MESSAGE['none'], 'stores': [], 'exclusionReason': None}

    stores = query('''
        SELECT 관리번호 AS storeId, 사업장명 AS name, 도로명주소 AS roadAddress
        FROM stores
        WHERE 주방키 = ? AND 관리번호 <> ? AND 영업상태 = '영업/정상'
        ORDER BY 사업장명''', (me['kitchenKey'], store_id))
    for s in stores:
        s['violations'] = query('''
            SELECT 처분일 AS date, 처분 AS action, 소분류 AS reason, 출처 AS source
            FROM violations
            WHERE 관리번호 = ? AND 위생 = 1 AND 처분일 >= ?
            ORDER BY 처분일 DESC''', (s['storeId'], START))

    return {'status': 'shared', 'message': MESSAGE['shared'], 'stores': stores,
            'exclusionReason': None}
