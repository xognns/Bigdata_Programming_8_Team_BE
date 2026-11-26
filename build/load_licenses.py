# ─────────────────────────────────────────────────────────────
# ⓪ 행안부 인허가 CSV(전국 일반·휴게음식점) → 서울 가게 명부 seoul_licenses.pkl
#
#   우리 DB의 "가게 명부(stores)"는 이 파일에서 나온다. 기준 번호 = 관리번호
#   원본: 행안부(LOCALDATA) 식품_일반음식점.csv, 식품_휴게음식점.csv (cp949 인코딩, 합쳐서 약 900MB)
#
# 사용 (data 폴더에서):  python ../build/load_licenses.py
#        → data/식품_일반음식점.csv, data/식품_휴게음식점.csv 를 읽어서 data/seoul_licenses.pkl 저장
# ─────────────────────────────────────────────────────────────
import csv, pickle

FILES = {'일반': '식품_일반음식점.csv', '휴게': '식품_휴게음식점.csv'}
# 우리가 쓰는 열만 남긴다 (대표자·전화번호 같은 개인정보 열은 원본에도 없지만, 쓸 열만 골라서 저장)
COLS = ['관리번호', '개방자치단체코드', '인허가일자', '영업상태명', '폐업일자', '사업장명', '업태구분명',
        '도로명주소', '지번주소', '시설총규모', '좌표정보(X)', '좌표정보(Y)']

seoul = []
for 구분, path in FILES.items():
    with open(path, encoding='cp949', errors='replace', newline='') as f:   # 행안부 파일은 cp949
        for r in csv.DictReader(f):
            주소 = (r['도로명주소'] or r['지번주소'] or '').strip()
            if not 주소.startswith('서울'): continue                          # 서울만
            x = {k: (r.get(k) or '').strip() for k in COLS}
            x['지번주소'] = r.get('지번주소') or ''
            x['구분'] = 구분                                                 # 일반 / 휴게
            seoul.append(x)
    print(구분, '누적', len(seoul))

pickle.dump(seoul, open('seoul_licenses.pkl', 'wb'))
print('서울 가게', len(seoul), '곳 → seoul_licenses.pkl')
