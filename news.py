"""뉴스 수집 · 검증 · 분류 · 저장.

1) 언론사가 직접 공개한 RSS와 DART 공시 목록에서 기사를 모읍니다.
   각 사이트 robots.txt가 허용하는 주소만 쓰고, RSS 리더라고 정직하게 밝히며,
   바뀐 게 없는 피드는 내려받지 않습니다(조건부 요청).
2) 사진·영상·광고·인사·부고·사설 같은 비(非)기사와 날짜를 알 수 없는 글은 버립니다.
3) 제목으로 분야(정치·경제·생활·사회·월드)와 세부 분류(속보·공시 …)를 붙이고,
   같은 소식을 몇 곳이 보도했는지 셉니다. 3곳 이상이면 '주요' 뉴스입니다.
4) (선택, 내 컴퓨터에서 실행할 때만) 네이버 검색 API는 사용자가 '네이버 검색' 탭을 열 때만
   그 자리에서 검색해 받은 그대로 보여 줍니다. 약관에 따라 우리 목록과 섞지 않고, 저장하지 않습니다.
Python 기본 라이브러리만 사용합니다.
"""

import gzip
import hashlib
import html
import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

import config
from sources import FEEDS, NAVER_QUERIES

KST = timezone(timedelta(hours=9))
UA = "NewsRadar/2.0 (personal RSS reader)"

try:  # 가상환경에는 certifi가 함께 설치되어 있음
    import certifi

    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover
    SSL_CTX = ssl.create_default_context()

DIRECT_INTERVAL = 300   # 언론사 RSS: 5분마다 (바뀐 게 없으면 내려받지 않음)
MAX_AGE_HOURS = 48      # 이틀 지난 뉴스는 버림
MAJOR_MIN = 3           # 3곳 이상이 함께 보도하면 '주요'
CACHE_VERSION = 3

# ──────────────────────────────────────────────────────────────
# 분류
# ──────────────────────────────────────────────────────────────
SECTIONS = ["정치", "경제", "생활", "사회", "월드"]
FINANCE = ["공시", "실적", "증자", "자사주", "특징주", "수급", "금리", "환율", "지수", "계약", "목표가", "세계최초"]
CATEGORIES = ["속보", "단독"] + SECTIONS + FINANCE   # 제목으로 붙이는 분류
VIRTUAL = ["주요"]                                  # 보도한 언론사 수로 정해지는 분류
ALL_TAGS = VIRTUAL + CATEGORIES

_RULES = {
    "속보": r"속보",
    "단독": r"[\[\(<【〈]\s*단독|^\s*단독\s*[:\]\s]",
    "정치": r"대통령|국회|여야|여당|야당|與|野|민주당|국민의힘|국힘|조국혁신당|개혁신당|진보당|원내대표|당대표|최고위원"
            r"|총리|국무회의|장관|청와대|탄핵|특검|국정감사|국감|총선|대선|지방선거|보궐선거|선거|공천|국회의원"
            r"|의원(?:들|실|단|총회)|정당(?![한하화성])|입법|법안|본회의|상임위|청문회|헌법재판소|헌재|개헌"
            r"|북한|北|김정은|통일부|외교부|국방부|정상회담|안보",
    "경제": r"경제|경기\s?(침체|둔화|회복|부양|전망|지표)|성장률|GDP|물가|인플레|고용|실업|취업자|일자리|수출|수입|무역"
            r"|경상수지|재정|세수|예산|세금|세제|부동산|집값|아파트|전세|월세|분양|청약|가계\s?(부채|대출)|대출|은행|보험"
            r"|카드사|증권|기업|산업|반도체|자동차|배터리|이차전지|조선업|철강|석유화학|유통|소비|매출|투자|금융|기재부"
            r"|기획재정부|금융위|금감원|공정위|산업부|국토부|가상자산|비트코인|주가|증시|상장|IPO|인수|합병",
    "생활": r"(요금|가격|값|물가|등록금|보험료|통신비|수수료|월세|전셋값)\s?(인상|인하|올라|오른|오르|내려|내린|동결|급등|폭등)"
            r"|공공요금|전기\s?요금|가스\s?요금|교통\s?요금|택시\s?요금|버스\s?요금|지하철\s?요금"
            r"|파업|총파업|운행\s?(중단|중지|차질|축소|재개)|결항|운항\s?(중단|차질)|(열차|항공|운행|출발|배송)\s?지연"
            r"|출근길|퇴근길|교통\s?(대란|혼잡|통제)|도로\s?통제"
            r"|먹통|(서비스|시스템|전산|통신|접속|결제|앱|네트워크|인터넷|송금|카드)\s?(장애|오류|불통)|장애\s?(발생|복구)"
            r"|해킹\s?(사고|피해|공격)|개인정보\s?(유출|침해)|정보\s?유출"
            r"|보이스\s?피싱|스미싱|피싱|사기\s?(주의|피해)|리콜|판매\s?중단|식중독|이물질"
            r"|독감|감염병|코로나|노로\s?바이러스|홍역|백일해|응급실|휴진|진료\s?(중단|차질)"
            r"|지원금|환급|신청\s?(접수|기간|마감)|감면|연말정산|바뀌는|달라지는|다음\s?달부터"
            r"|새해부터|내년부터|과태료",
    "사회": r"경찰|검찰|법원|판사|재판|판결|선고|기소|구속|영장|체포|수사|압수\s?수색|혐의|피의자|피고인|징역|벌금형|집행유예"
            r"|사건|사고(?![팔파])|화재|추락|붕괴|폭발|사망|숨져|숨진|부상자|실종|살인|폭행|성범죄|마약|음주\s?운전"
            r"|교육|학교|학생|교사|대학|입시|수능|의대|노조|노동|근로|최저임금|저출산|출산|고령|복지|요양|의사|간호|전공의"
            r"|환경|기후",
    "공시": r"공시|최대주주\s?변경|주요사항\s?보고|타법인\s?주식|지분\s?(취득|처분|매각)|주식\s?\d.{0,12}(취득|처분)"
            r"|합병\s?결정|분할\s?결정|상장\s?폐지|거래\s?정지|관리\s?종목|투자\s?(주의|경고)|불성실",
    "실적": r"실적|영업\s?이익|영업\s?손실|영업익|순이익|순손실|당기\s?순|매출액|매출\s?\d|어닝|흑자\s?전환|흑전|적자\s?(전환|지속|확대|축소)"
            r"|흑자\s?(지속|확대)|컨센서스|잠정\s?(실적|치)|사상\s?최대\s?(매출|실적|이익)|역대\s?최대\s?(매출|실적|이익)",
    "증자": r"증자|전환\s?사채|\bCB\b|신주\s?인수권|\bBW\b|교환\s?사채|제3자\s?배정|신주\s?발행|감자|주식\s?병합|액면\s?분할",
    "자사주": r"자사주|자기\s?주식|주식\s?소각|소각\s?결정|주주\s?환원|밸류\s?업",
    "수급": r"수급|순매수|순매도|매수세|매도세|공매도|프로그램\s?(매매|매수|매도)|연기금|외인"
            r"|외국인\s?(투자자|매수|매도|자금|지분|순|이탈|유입|보유|들|은|이)|기관\s?(투자자|매수|매도|순)"
            r"|개인\s?(투자자|매수|매도|순)|개미|자금\s?(유입|유출|이탈)|빚투|신용\s?잔고|예탁금",
    "금리": r"금리|연준|\bFed\b|\bFOMC\b|국채|국고채|금통위|한국은행|(?<![가-힣])한은(?!행)|파월|통화\s?정책|긴축|양적\s?완화"
            r"|채권\s?(시장|금리|가격|투자|운용|발행|마감)|\[채권|채권-|\bECB\b|\bBOJ\b|일본은행|일銀|회사채|빅컷|베이비\s?스텝",
    "환율": r"환율|원[·\.\-/]?달러|원화|달러화|달러\s?(강세|약세|인덱스|가치)|엔화|엔[·/]?달러|엔저|엔고|위안화"
            r"|외환|환시|외화|\bDXY\b",
    "지수": r"코스피|코스닥|KOSPI|KOSDAQ|나스닥|다우(?!데이타|기술|키움|케미칼|듀폰)|S&P"
            r"|(닛케이|니케이)\s?(지수|225|평균|상승|하락|급등|급락|마감|반등|\d)|항셍|상하이\s?종합|증시|\bVIX\b|지수"
            r"|마감\s?시황|장\s?마감|선물\s?(시장|지수)|야간\s?선물",
    "계약": r"계약|수주|\bMOU\b|업무\s?협약|협약|양해\s?각서|납품|라이선스|기술\s?이전|파트너십|제휴",
    "목표가": r"목표가|목표\s?주가|투자\s?의견|커버리지|리포트|레이팅|비중\s?(확대|축소)|매수\s?(유지|의견|추천)"
              r"|중립\s?(유지|하향)|\bTP\b",
    "세계최초": r"세계\s?최초|세계\s?첫|국내\s?최초|국내\s?첫|업계\s?최초|업계\s?첫|글로벌\s?최초|아시아\s?최초"
                r"|(첫|최초)\s?(상용화|양산)",
    "월드": r"미국|美|중국|中(?!企)|일본|日|유럽|\bEU\b|트럼프|뉴욕|월가|월\s?스트리트|백악관|시진핑|러시아"
            r"|우크라|중동|이스라엘|이란|인도\b|베트남|대만|영국|독일|프랑스|\bG7\b|\bG20\b|OPEC|유가|\bIMF\b"
            r"|\bWTO\b|엔비디아|테슬라|애플|TSMC|아마존|마이크로소프트|브라질|멕시코|캐나다|호주|사우디|홍콩|싱가포르"
            r"|인도네시아|亞증시|아시아\s?증시",
}
RULES = {k: re.compile(v, re.I) for k, v in _RULES.items()}
TITLE_ONLY = ("속보", "단독")  # 제목에 써 있어야만 붙는 분류
# 날씨·재난: 국내 소식이면 '생활'. 해외 재난(제목에 외국이 나오면)은 '월드'에만
DISASTER = re.compile(r"한파|폭설|대설|폭우|호우|태풍|폭염|미세먼지|황사|지진|산불|홍수|침수|정전|단수|재난\s?문자|대피"
                      r"|(강풍|풍랑|건조|지진해일)\s?(특보|주의보|경보)")

# 특징주 = 개별 종목의 움직임. 지수·코인·환율 등 시장 전체 소식은 제외
FEATURED_WORD = re.compile(r"특징주|상한가|하한가|신고가|신저가|52주")
STOCK_MOVE = re.compile(r"급등|급락|폭등|폭락|\d+(\.\d+)?%\s?[↑↓]|\d+(\.\d+)?%\s?(상승|하락|올라|내려|뛰|빠)|주가\s?\d"
                        r"|(株|주)\s?(강세|약세)")
MARKET_WIDE = re.compile(r"코스피|코스닥|나스닥|다우|S&P|지수|증시|비트코인|이더리움|가상자산|코인|환율|유가|금값|국채|채권|원화|달러|집값|아파트")
# 분야 구분 없는 '전체' 피드에 섞여 오는 스포츠·연예 기사
SPORTS_ENT = re.compile(
    r"프로야구|KBO|K리그|EPL|프리미어리그|챔피언스리그|메이저리그|MLB|NBA|PGA|LPGA|골프|축구|야구|농구|배구|올림픽|월드컵"
    r"|국가대표팀|홈런|타율|골키퍼|아이돌|컴백|뮤직비디오|드라마|예능|시청률|팬미팅|걸그룹|보이그룹|열애|박스오피스|개봉"
    r"|프로축구|프로농구|프로배구|분데스리가|라리가|세리에A|U-?\d{2}\b|뉴캐슬|토트넘|맨유|맨시티|리버풀|아스널|첼시"
    r"|[가-힣]{2,}전\s?(연기|취소)"
)


def classify(title, base_tags=()):
    tags = set(base_tags)
    for name, rx in RULES.items():
        if rx.search(title):
            tags.add(name)
    if FEATURED_WORD.search(title) or (STOCK_MOVE.search(title) and not MARKET_WIDE.search(title)):
        tags.add("특징주")
    if DISASTER.search(title) and "월드" not in tags and not SPORTS_ENT.search(title):
        tags.add("생활")
    if tags & set(FINANCE):
        tags.add("경제")  # 증시·기업 소식은 모두 경제 분야
    return [c for c in CATEGORIES if c in tags]


# ──────────────────────────────────────────────────────────────
# 기사가 아닌 것 걸러내기
# ──────────────────────────────────────────────────────────────
# 사진·영상·표·게시판·인사·부고·광고성 글, 사설·칼럼 등 의견 글
JUNK_TITLE = re.compile(
    r"[\[【<(〈]\s*(포토|사진|화보|영상|동영상|포토뉴스|인사|부고|게시판|알림|광고|AD|PR|표|동정|카드뉴스|만평|운세"
    r"|오늘의\s?운세|날씨|모집|이벤트|신간|사고|정정|바로잡습니다|반론보도|오늘의\s?(주요\s?)?일정|주요\s?일정"
    r"|사설|칼럼|기고|시론|시평|오피니언|논단|포럼|기자수첩|데스크|데스크칼럼|만물상|여적|횡설수설|분수대|이슈\s?톡"
    r"|대학\s?소식|종목\s?상담[^\]】>)〉]*|헤드라인|뉴스\s?브리핑|모닝\s?브리핑|이\s?시각[^\]】>)〉]*)\s*[\]】>)〉]"
    r"|이\s?시각\s?헤드라인"
    r"|[\[【(〈［][^\]】)〉］]{1,15}?\s?(칼럼|기고|시론|시평|논단|기자수첩|에세이)\s*[\]】)〉］]"  # [홍길동 칼럼]
    r"|^\s*(부고|인사|게시판|포토)\s|MK시그널|투자\s?유의\s?안내",
    re.I,
)
# 연예·스포츠·의견 등 관련 없는 섹션
EXCLUDE_URL = re.compile(r"/(entertainment|sports?|enter|star|culture|life|people|photo|video|vod|opinion|column|editorial)/", re.I)
EXCLUDE_HOST = re.compile(r"^(sports?|star|enter|entertain|ent|photo|game)\.", re.I)


def host_of(url):
    try:
        h = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    except Exception:
        return ""
    return h[4:] if h.startswith("www.") else h


# ──────────────────────────────────────────────────────────────
# HTTP · 파싱 도우미
# ──────────────────────────────────────────────────────────────
class _Redirect308(urllib.request.HTTPRedirectHandler):
    """Python 3.9의 urllib은 308 리다이렉트를 따라가지 못해서 301처럼 처리"""

    def http_error_308(self, req, fp, code, msg, headers):
        return self.http_error_301(req, fp, 301, msg, headers)


OPENER = urllib.request.build_opener(_Redirect308, urllib.request.HTTPSHandler(context=SSL_CTX))


def http_get(url, timeout=12, max_bytes=6_000_000, headers=None):
    """반환: (본문 bytes, 문자셋, 최종 주소, 응답 헤더). 304(바뀐 것 없음)는 HTTPError로 올라감"""
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with OPENER.open(req, timeout=timeout) as r:
        data = r.read(max_bytes)
        if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
            data = gzip.decompress(data)
        return data, r.headers.get_content_charset(), r.geturl(), r.headers


def decode_bytes(data, charset=None):
    if not charset:
        m = re.search(rb"""(?:encoding|charset)\s*=\s*["']?([A-Za-z0-9_\-]+)""", data[:3000])
        charset = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    charset = charset.lower()
    if charset in ("euc-kr", "ks_c_5601-1987", "ksc5601"):
        charset = "cp949"
    for enc in (charset, "utf-8", "cp949"):
        try:
            return data.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", "replace")


ITEM_RE = re.compile(r"<item\b[^>]*>(.*?)</item>", re.S | re.I)
TAG_STRIP = re.compile(r"<[^>]+>")
WS = re.compile(r"\s+")


def get_tag(block, name):
    m = re.search(r"<%s\b[^>]*>(.*?)</%s\s*>" % (re.escape(name), re.escape(name)), block, re.S | re.I)
    if not m:
        return ""
    v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
    return v.strip()


# 일부 언론사(프레시안 등) RSS는 &quot; 에서 & 를 빼먹고 "quot;" 로 보냄 → 원래 문자로 고침.
# 일반 낱말과 헷갈리지 않는 이름만 고침 (amp·lt·gt 처럼 짧은 건 건드리지 않음)
BARE_ENTITY = re.compile(r"(?<!&)(quot|hellip|middot|lsquo|rsquo|ldquo|rdquo|nbsp|apos|#0?39|#34);")


def clean_text(s):
    s = html.unescape(s or "")
    s = TAG_STRIP.sub(" ", s)
    if "&" in s:
        s = html.unescape(s)
    if ";" in s:
        s = BARE_ENTITY.sub(lambda m: html.unescape("&%s;" % m.group(1)), s)
    return WS.sub(" ", s).strip()


_NUMERIC_DATE = re.compile(r"(\d{1,2})\s+(\d{1,2})\s+(\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([+-]\d{2}:?\d{2})?")


def parse_time(s):
    """여러 언론사의 제각각인 날짜 형식을 읽음. 못 읽으면 None (시각을 지어내지 않음)"""
    s = (s or "").strip()
    if not s or s.startswith("Mon, 01 Jan 0001"):
        return None
    try:
        dt = parsedate_to_datetime(re.sub(r"([+-]\d\d):(\d\d)$", r"\1\2", s))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)
        return dt.timestamp()
    except Exception:
        pass
    try:
        iso = s.replace("Z", "+00:00").replace(" ", "T", 1)
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)  # 시간대가 없으면 한국 시간으로 간주
        return dt.timestamp()
    except Exception:
        pass
    m = _NUMERIC_DATE.search(s)  # 예: "Mon, 21 12 2026 16:36:02 +0900" (월이 숫자)
    if m:
        d, mo, y, hh, mm, ss, tz = m.groups()
        try:
            tzinfo = KST
            if tz:
                tz = tz.replace(":", "")
                sign = 1 if tz[0] == "+" else -1
                tzinfo = timezone(sign * timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5])))
            return datetime(int(y), int(mo), int(d), int(hh), int(mm), int(ss or 0), tzinfo=tzinfo).timestamp()
        except ValueError:
            return None
    return None


BRACKETS = re.compile(r"\[[^\]]{0,20}\]|\([^)]{0,12}\)|<[^>]{0,12}>|【[^】]{0,12}】")
NONWORD = re.compile(r"[^0-9A-Za-z가-힣]")


def title_key(title):
    t = BRACKETS.sub("", title)
    return NONWORD.sub("", t).lower()[:60]


def url_key(url):
    """같은 기사 주소인지 비교하려고 http/https, www, m., 끝의 / 차이를 없앰"""
    try:
        p = urllib.parse.urlparse(url)
    except Exception:
        return url
    host = p.netloc.lower()
    for pre in ("www.", "m.", "mobile."):
        if host.startswith(pre):
            host = host[len(pre):]
    return host + p.path.rstrip("/") + ("?" + p.query if p.query else "")


URL_DATE = re.compile(r"/(20\d{2})(\d{2})(\d{2})\d*")


def fix_future(ts, link, now):
    """미래 시각 고치기. 지면 발행일(다음 날)을 날짜로 쓰는 언론사가 있어서(예: 국민일보),
    기사 주소에 날짜가 있으면 그 날짜 + 원래 시각으로, 없으면 처음 본 지금 시각으로."""
    m = URL_DATE.search(urllib.parse.urlparse(link).path)
    if m:
        try:
            t = datetime.fromtimestamp(ts, KST)
            fixed = t.replace(year=int(m.group(1)), month=int(m.group(2)), day=int(m.group(3))).timestamp()
            if fixed <= now + 300:
                return fixed
        except ValueError:
            pass
    return now


def _item(title, link, source, ts, tags, desc, dart=False):
    return {
        "id": hashlib.sha1(link.encode("utf-8")).hexdigest()[:12],
        "title": title,
        "link": link,
        "source": source,
        "ts": int(ts),
        "tags": tags,
        "desc": desc,
        "dart": dart,
    }


def _accept(title, link, ts, now):
    """기사로 받아들일지 판단: 제목·주소·날짜가 온전하고, 비기사가 아니며, 너무 오래되지 않았을 것"""
    if not title or len(title) < 6 or not link.startswith("http"):
        return False
    if JUNK_TITLE.search(title) or EXCLUDE_URL.search(link) or EXCLUDE_HOST.match(host_of(link)):
        return False
    if ts is None or now - ts > MAX_AGE_HOURS * 3600:
        return False
    return True


def parse_feed(text, source, base_tags):
    """언론사 RSS → 기사 목록"""
    now = time.time()
    dart = source == "DART 공시"
    out = []
    for block in ITEM_RE.findall(text):
        title = clean_text(get_tag(block, "title"))
        link = clean_text(get_tag(block, "link")) or clean_text(get_tag(block, "guid"))
        ts = parse_time(get_tag(block, "pubDate") or get_tag(block, "dc:date"))
        if ts and ts > now + 300:
            ts = fix_future(ts, link, now)
        if not _accept(title, link, ts, now):
            continue
        if not base_tags and SPORTS_ENT.search(title):
            continue  # 분야 없는 '전체' 피드의 스포츠·연예 기사
        tags = classify(title, base_tags)
        if not tags:
            continue  # 어느 분류에도 속하지 않는 뉴스는 제외
        if dart:
            desc = clean_text(get_tag(block, "dc:creator"))
        else:
            desc = clean_text(get_tag(block, "description"))[:160]
        out.append(_item(title, link, source, ts, tags, desc, dart))
    return out


# ──────────────────────────────────────────────────────────────
# 네이버 검색 API (선택) — 요청이 있을 때만 검색, 결과는 받은 그대로 보여 주고 저장하지 않음
# ──────────────────────────────────────────────────────────────
NAVER_HUB = "https://naverapihub.apigw.ntruss.com/search/v1/news"   # 2026-06-25부터 (네이버 클라우드 API HUB)
NAVER_LEGACY = "https://openapi.naver.com/v1/search/news.json"     # 예전 개발자센터 키


class NaverError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def naver_search(q, cid, secret, mode, display=30):
    params = {"query": q, "display": display, "start": 1, "sort": "date"}
    if mode == "hub":
        url = NAVER_HUB + "?" + urllib.parse.urlencode(dict(params, format="json"))
        headers = {"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": secret}
    else:
        url = NAVER_LEGACY + "?" + urllib.parse.urlencode(params)
        headers = {"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": secret}
    headers.update({"User-Agent": UA, "Accept": "application/json"})
    try:
        with OPENER.open(urllib.request.Request(url, headers=headers), timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise NaverError(e.code, "키가 올바르지 않거나 검색 API를 구독하지 않았어요")
        if e.code == 429:
            raise NaverError(e.code, "호출 한도를 넘었어요")
        raise NaverError(e.code, "네이버 API 오류 (HTTP %d)" % e.code)
    out = []
    for it in data.get("items", []):
        # 약관: 결과(제목·요약·주소)를 고치지 않고 그대로 전달. ts는 시간 표시용으로만 덧붙임
        out.append({
            "title": it.get("title", ""), "description": it.get("description", ""),
            "originallink": it.get("originallink", ""), "link": it.get("link", ""),
            "pubDate": it.get("pubDate", ""), "ts": int(parse_time(it.get("pubDate")) or 0),
        })
    return out


# ──────────────────────────────────────────────────────────────
# 같은 소식 묶기 → '주요', 'N곳 보도', '지금 많이 보도되는 뉴스' (AI 없이도 동작)
# ──────────────────────────────────────────────────────────────
STOP = set(
    "기자 오늘 내일 어제 대한 관련 이번 지난 올해 내년 작년 위해 통해 대해 가운데 이후 이전 따라 사실 상황 "
    "이상 이하 정도 경우 기준 발표 전망 예정 추진 확대 강화 계획 영향 우려 기대 가능 최대 최고 종합 속보 단독 "
    "특징주 공시 뉴스 서울 한국 국내 정부 시장 업계 기업 투자 증시 주가".split()
)
PARTICLES = ("에서", "으로", "에게", "까지", "부터", "보다", "처럼", "은", "는", "이", "가", "을", "를", "에", "의",
             "로", "도", "와", "과", "만", "서")


def topic_tokens(title):
    t = BRACKETS.sub(" ", title)
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", t)
    out = set()
    for w in words:
        for p in PARTICLES:
            if len(w) > len(p) + 1 and w.endswith(p):
                w = w[: -len(p)]
                break
        if len(w) >= 2 and w not in STOP and not w.isdigit():
            out.add(w.lower())
    return out


def cluster(items):
    """제목 단어가 절반 이상 겹치면 같은 소식으로 묶음 (단어 색인으로 빠르게)"""
    clusters, index = [], {}
    for it in items:
        tok = topic_tokens(it["title"])
        if len(tok) < 2:
            continue
        counts = {}
        for t in tok:
            for ci in index.get(t, ()):
                counts[ci] = counts.get(ci, 0) + 1
        best, best_score = None, 0.0
        for ci, inter in counts.items():
            if inter < 2:
                continue
            score = inter / min(len(tok), len(clusters[ci][0]))
            if score > best_score:
                best, best_score = ci, score
        if best is not None and best_score >= 0.5:
            clusters[best][1].append(it)
        else:
            clusters.append((tok, [it]))
            for t in tok:
                index.setdefault(t, []).append(len(clusters) - 1)
    return [members for _, members in clusters]


def _sources_of(members):
    out = []
    for m in members:
        if m["source"] not in out:
            out.append(m["source"])
    return out


def analyze_coverage(items):
    """반환: (많이 보도되는 뉴스 목록, {id: 보도한 언론사 수}, {id: 같은 소식 묶음 id})"""
    now = time.time()
    base = [it for it in items if not it["dart"]]
    cross, group = {}, {}
    for members in cluster([it for it in base if now - it["ts"] < 24 * 3600]):
        n = len(_sources_of(members))
        if n >= 2:
            gid = min(members, key=lambda m: m["ts"])["id"]  # 처음 보도한 기사 id를 묶음 이름으로
            for m in members:
                cross[m["id"]] = n
                group[m["id"]] = gid
    hot = []
    for members in cluster([it for it in base if now - it["ts"] < 12 * 3600]):
        sources = _sources_of(members)
        if len(sources) < MAJOR_MIN:
            continue
        rep = members[0]  # 가장 최근 기사 (제목에 최신 내용이 담김)
        hot.append({
            "id": rep["id"], "title": rep["title"], "link": rep["link"], "source": rep["source"],
            "ts": max(m["ts"] for m in members), "first": min(m["ts"] for m in members),
            "count": len(sources), "sources": sources[:8],
            "tags": [c for c in CATEGORIES if any(c in m["tags"] for m in members)][:4],
            "ids": [m["id"] for m in members][:40],
        })
    hot.sort(key=lambda r: (r["count"], r["ts"]), reverse=True)
    return hot[:10], cross, group


# ──────────────────────────────────────────────────────────────
# 저장소 + 주기적 수집
# ──────────────────────────────────────────────────────────────
class NewsStore:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.cache_path = os.path.join(data_dir, "news_cache.json")
        self.lock = threading.Lock()
        self.items = {}          # id -> 기사
        self.by_key = {}         # (언론사, 정규화된 제목) -> id
        self.by_url = {}         # 정규화된 주소 -> id
        self.redirects = {}      # 합쳐져 사라진 기사 id -> 남은 기사 id
        self.updated_at = 0
        self.hot = []
        self.sources = {}        # 피드 주소 -> {name, ok, count, error}
        self.feed_meta = {}      # 피드 주소 -> {etag, modified} (바뀐 것만 받기)
        self.naver = {"on": False, "ok": None, "error": None, "mode": None}
        self._refreshing = threading.Lock()
        self._wake = threading.Event()
        self._load()

    # ── 캐시 ──
    def _load(self):
        try:
            with open(self.cache_path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return
        except Exception as e:
            print("캐시를 읽지 못했습니다:", e)
            return
        self.import_state(data)

    def import_state(self, data):
        """저장해 둔 상태(로컬 캐시 또는 사이트에 올라간 news.json)를 불러옴"""
        if not data or data.get("version") != CACHE_VERSION:
            return False  # 예전 형식은 버리고 새로 모음
        cutoff = time.time() - MAX_AGE_HOURS * 3600
        for it in data.get("items", []):
            if it.get("ts", 0) >= cutoff:
                self.items[it["id"]] = it
        st = data.get("state") or {}
        self.feed_meta = st.get("feed_meta") or {}
        self.sources = st.get("sources") or {}
        self.updated_at = data.get("updated_at", 0)
        self._reindex()
        self.hot, cross, group = analyze_coverage(self._sorted())
        self._apply_cross(cross, group)
        return True

    def _state(self):
        return {"feed_meta": self.feed_meta, "sources": self.sources}

    def _save(self):
        os.makedirs(self.data_dir, exist_ok=True)
        tmp = self.cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": CACHE_VERSION, "updated_at": self.updated_at, "items": list(self.items.values()),
                       "state": self._state()}, f, ensure_ascii=False)
        os.replace(tmp, self.cache_path)

    def _sorted(self):
        return sorted(self.items.values(), key=lambda x: x["ts"], reverse=True)

    def _reindex(self):
        self.by_key, self.by_url = {}, {}
        for k, v in self.items.items():
            tk = title_key(v["title"])
            if len(tk) >= 8:
                self.by_key[(v["source"], tk)] = k
            self.by_url[url_key(v["link"])] = k

    def _apply_cross(self, cross, group):
        for k, v in self.items.items():
            v["cross"] = cross.get(k, 0)
            if k in group:
                v["cl"] = group[k]
            else:
                v.pop("cl", None)

    # ── 병합 (중복 제거) ──
    def _merge(self, new_items, now):
        """같은 주소, 또는 같은 언론사의 같은 제목이면 하나로 합침 (다른 언론사 기사는 따로 두고 '같은 소식'으로 묶음)"""
        added = 0
        for it in new_items:
            known = self.redirects.get(it["id"], it["id"])
            dup = known if known in self.items else self.by_url.get(url_key(it["link"]))
            if dup is None:
                tk = title_key(it["title"])
                dup = self.by_key.get((it["source"], tk)) if len(tk) >= 8 else None
            if dup and dup in self.items:
                old = self.items[dup]
                # 여러 섹션 피드의 분류를 합침. 단, 속보·단독은 화면에 남는 제목에 있을 때만
                old["tags"] = [c for c in CATEGORIES
                               if c in old["tags"] or (c in it["tags"] and c not in TITLE_ONLY)]
                if dup != it["id"]:
                    self.redirects[it["id"]] = dup
                continue
            it["seen"] = now  # 처음 발견한 시각 (새 뉴스 표시용)
            self.items[it["id"]] = it
            tk = title_key(it["title"])
            if len(tk) >= 8:
                self.by_key[(it["source"], tk)] = it["id"]
            self.by_url[url_key(it["link"])] = it["id"]
            added += 1
        return added

    def _prune(self):
        cutoff = time.time() - MAX_AGE_HOURS * 3600
        for k in [k for k, v in self.items.items() if v["ts"] < cutoff]:
            del self.items[k]
        self.redirects = {k: v for k, v in self.redirects.items() if v in self.items}
        self._reindex()

    # ── 수집 ──
    def _fetch_rss(self, name, url, base_tags):
        """반환: (주소, 이름, 기사 목록 또는 None(바뀐 것 없음), 오류, 캐시 검증값)"""
        meta = self.feed_meta.get(url) or {}
        cond = {}
        if meta.get("etag"):
            cond["If-None-Match"] = meta["etag"]
        if meta.get("modified"):
            cond["If-Modified-Since"] = meta["modified"]
        try:
            data, charset, _, headers = http_get(url, headers=cond)
            new_meta = {"etag": headers.get("ETag"), "modified": headers.get("Last-Modified")}
            return url, name, parse_feed(decode_bytes(data, charset), name, base_tags), None, new_meta
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return url, name, None, None, meta
            return url, name, [], "HTTP %d" % e.code, {}
        except Exception as e:
            return url, name, [], "%s: %s" % (type(e).__name__, str(e)[:100]), {}

    @staticmethod
    def naver_keys():
        cfg = config.read()
        cid = cfg.get("naver_id") or os.environ.get("NAVER_CLIENT_ID") or ""
        secret = cfg.get("naver_secret") or os.environ.get("NAVER_CLIENT_SECRET") or ""
        return cid.strip(), secret.strip()

    def _naver_mode_for(self, cid, secret):
        """새 API HUB 주소를 먼저, 안 되면 예전 개발자센터 주소로 시험해서 쓸 곳을 정함"""
        last_err = None
        for mode in ("hub", "legacy"):
            try:
                naver_search("뉴스", cid, secret, mode, display=1)
                return mode, None
            except NaverError as e:
                last_err = e
                if e.code not in (401, 403, 404):
                    break
            except Exception as e:
                last_err = NaverError(0, "%s: %s" % (type(e).__name__, str(e)[:80]))
        return None, str(last_err) if last_err else "알 수 없는 오류"

    def naver_status(self):
        cid, secret = self.naver_keys()
        if not (cid and secret):
            return {"on": False, "ok": None, "error": None, "mode": None}
        return dict(self.naver, on=True)

    def test_naver(self):
        """설정에서 키를 저장했을 때 바로 확인"""
        cid, secret = self.naver_keys()
        if not (cid and secret):
            self.naver = {"on": False, "ok": None, "error": None, "mode": None}
            return self.naver
        mode, err = self._naver_mode_for(cid, secret)
        self.naver = {"on": True, "ok": mode is not None, "error": err, "mode": mode}
        return self.naver

    def naver_live(self, cat):
        """'네이버 검색' 탭을 열었을 때만 그 자리에서 검색합니다. 결과는 저장하지 않습니다."""
        q = NAVER_QUERIES.get(cat)
        if not q:
            raise NaverError(0, "이 분류는 네이버 검색어가 없어요")
        cid, secret = self.naver_keys()
        if not (cid and secret):
            raise NaverError(0, "네이버 API 키가 설정되지 않았어요")
        mode = self.naver.get("mode")
        if mode not in ("hub", "legacy"):
            mode, err = self._naver_mode_for(cid, secret)
            self.naver = {"on": True, "ok": mode is not None, "error": err, "mode": mode}
            if not mode:
                raise NaverError(0, err)
        try:
            items = naver_search(q, cid, secret, mode)
        except NaverError as e:
            if e.code in (401, 403):
                self.naver = {"on": True, "ok": False, "error": str(e), "mode": None}
            raise
        self.naver = {"on": True, "ok": True, "error": None, "mode": mode}
        return {"q": q, "at": int(time.time()), "items": items}

    def refresh(self, force=False):
        if not self._refreshing.acquire(blocking=False):
            return 0  # 이미 수집 중
        try:
            now = time.time()
            with ThreadPoolExecutor(max_workers=12) as ex:
                results = list(ex.map(lambda f: self._fetch_rss(*f), FEEDS))
            with self.lock:
                added = 0
                for url, name, items, err, meta in results:
                    if items is not None:
                        added += self._merge(items, now)
                    prev = self.sources.get(url) or {}
                    self.sources[url] = {"name": name, "ok": err is None,
                                         "count": prev.get("count", 0) if items is None else len(items), "error": err}
                    self.feed_meta[url] = meta if err is None else {}
                self._prune()
                self.updated_at = int(time.time())
                self.hot, cross, group = analyze_coverage(self._sorted())
                self._apply_cross(cross, group)
                self._save()
            ok = sum(1 for r in results if r[3] is None)
            same = sum(1 for r in results if r[2] is None)
            print("[%s] 뉴스 수집: 피드 %d/%d 성공(변화 없음 %d), 새 뉴스 %d건, 전체 %d건" % (
                datetime.now(KST).strftime("%H:%M:%S"), ok, len(results), same, added, len(self.items)), flush=True)
            return added
        finally:
            self._refreshing.release()

    def start(self):
        def loop():
            while True:
                try:
                    self.refresh()
                except Exception as e:  # 수집 오류가 서버를 멈추지 않도록
                    print("수집 오류:", e)
                self._wake.wait(DIRECT_INTERVAL)
                self._wake.clear()

        threading.Thread(target=loop, daemon=True).start()

    def refresh_now(self):
        self._wake.set()  # 수집 루프를 깨워 바로 한 번 더 수집

    # ── 조회 ──
    def snapshot(self, since=0):
        with self.lock:
            items = [it for it in self._sorted() if it.get("seen", 0) > since] if since else self._sorted()
            snap = {
                "version": CACHE_VERSION,
                "updated_at": self.updated_at,
                "refreshing": self._refreshing.locked(),
                "items": items,
                "hot": self.hot,
                "categories": ALL_TAGS,
                "queries": NAVER_QUERIES,
                "source_ok": sum(1 for s in self.sources.values() if s["ok"]),
                "source_total": len(self.sources),
                "status": {
                    "feeds_ok": sum(1 for s in self.sources.values() if s["ok"]),
                    "feeds_total": len(self.sources),
                    "outlets": len({s["name"] for s in self.sources.values() if s["ok"]}),
                    "items": len(self.items),
                    "naver": self.naver_status(),
                },
                "server_time": int(time.time()),
            }
            return snap

    def full_state(self):
        """사이트용 news.json: 화면에 필요한 것 + 다음 수집 때 이어받을 상태"""
        snap = self.snapshot()
        with self.lock:
            snap["state"] = self._state()
        snap.pop("refreshing", None)
        return snap

    def get(self, item_id):
        item_id = self.redirects.get(item_id, item_id)
        with self.lock:
            return dict(self.items[item_id]) if item_id in self.items else None

    def siblings(self, item_id, limit=12):
        """같은 소식을 다룬 다른 언론사 기사 (AI 분석 때 함께 참고)"""
        with self.lock:
            it = self.items.get(self.redirects.get(item_id, item_id))
            if not it or not it.get("cl"):
                return []
            out = [dict(v) for v in self.items.values() if v.get("cl") == it["cl"] and v["id"] != it["id"]]
        out.sort(key=lambda x: x["ts"], reverse=True)
        return out[:limit]

    def all_items(self):
        with self.lock:
            return [dict(x) for x in self._sorted()]


# ──────────────────────────────────────────────────────────────
# 기사 본문 추출 (AI 분석용 — 사용자가 분석 버튼을 눌렀을 때만)
# ──────────────────────────────────────────────────────────────
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "button", "select",
            "iframe", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_a = 0
        self.chunks = []
        self.meta = {}
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        elif tag == "a":
            self.in_a += 1
        elif tag == "meta":
            a = dict(attrs)
            key = a.get("property") or a.get("name")
            if key in ("og:description", "description", "og:title") and a.get("content"):
                self.meta.setdefault(key, a["content"])
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3", "section", "article", "td"):
            self._flush()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1
        elif tag == "a" and self.in_a:
            self.in_a -= 1
        if tag in ("p", "div", "li", "h1", "h2", "h3", "section", "article", "td"):
            self._flush()

    def handle_data(self, data):
        if self.skip_depth or self.in_a:
            return
        self.buf.append(data)

    def _flush(self):
        if self.buf:
            text = WS.sub(" ", "".join(self.buf)).strip()
            if text:
                self.chunks.append(text)
            self.buf = []


SENTENCE = re.compile(r"(다|요|음|함|됨|임)[.\"”’]|[.!?][\"”’]?$")


def fetch_article_text(url, limit=12000):
    """기사 페이지에서 본문으로 보이는 문장만 추려냅니다."""
    data, charset, _, _ = http_get(url, timeout=12, max_bytes=3_000_000)
    p = _TextExtractor()
    p.feed(decode_bytes(data, charset))
    p._flush()
    seen, body = set(), []
    for c in p.chunks:
        if len(c) < 25 or not re.search(r"[가-힣]", c) or c in seen:
            continue
        if not SENTENCE.search(c):
            continue
        if re.search(r"무단\s?전재|재배포\s?금지|Copyright|ⓒ|저작권자", c) and len(c) < 120:
            continue
        seen.add(c)
        body.append(c)
    text = "\n".join(body)
    if len(text) < 150:
        text = (p.meta.get("og:description") or p.meta.get("description") or "") + "\n" + text
    return text.strip()[:limit]
