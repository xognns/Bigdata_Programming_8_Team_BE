# ─────────────────────────────────────────────────────────────
# 식약처 행정처분 공개(I2630, 전국 영업정지 이상) → data/i2630.json
#
#   ⚠️ API 키가 필요하다. 키는 코드·깃허브에 절대 넣지 말고 환경변수로만 넘긴다.
#   ⚠️ 원본에는 대표자명(PRSDNT_NM)·전화번호(TELNO)가 있다 → 저장할 때 뺀다 (정책: 대표자 수집 안 함)
#   키가 없는 팀원은 병윤이 드라이브로 준 i2630.json 을 data 폴더에 넣으면 된다.
#
# 사용 (data 폴더에서):  FOODSAFETY_API_KEY=발급받은키 python ../build/fetch_i2630.py
# ─────────────────────────────────────────────────────────────
import json, os, sys, time, urllib.request

key = os.environ.get('FOODSAFETY_API_KEY')
if not key: sys.exit('환경변수 FOODSAFETY_API_KEY 가 없습니다')
URL = f'http://openapi.foodsafetykorea.go.kr/api/{key}/I2630/json/{{}}/{{}}'
KEEP = ['DSPSDTLS_SEQ', 'LCNS_NO', 'PRCSCITYPOINT_BSSHNM', 'INDUTY_CD_NM', 'ADDR',
        'DSPS_DCSNDT', 'DSPS_TYPECD_NM', 'DSPS_INSTTCD_NM', 'VILTCN']   # 쓸 열만 (대표자·전화 제외)

def get(s, e):
    """s번째~e번째 줄 받기 (서버가 가끔 끊겨서 5번까지 재시도)"""
    for a in range(5):
        try:
            with urllib.request.urlopen(URL.format(s, e), timeout=120) as r:
                return json.load(r)['I2630']
        except Exception as ex:
            err = ex; time.sleep(10 * (a + 1))
    raise err

total = int(get(1, 1)['total_count'])
rows = []
for s in range(1, total + 1, 1000):                    # 한 번에 1000줄씩
    rows += get(s, min(s + 999, total)).get('row', [])
rows = [{k: r.get(k) for k in KEEP} for r in rows]
json.dump(rows, open('i2630.json', 'w'), ensure_ascii=False)
print(f'{len(rows)}/{total}건 → i2630.json')
