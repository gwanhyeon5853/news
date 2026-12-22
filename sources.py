"""뉴스 출처 목록.

FEEDS
    언론사가 직접 공개한 RSS. 가장 정확합니다(기사 주소·시각을 언론사가 그대로 줌).
    각 사이트의 robots.txt가 허용하는 주소만 넣었습니다.
    - 구글 뉴스 RSS: 구글 robots.txt가 /rss 를 막고, 구글 약관이 그런 자동 접근을 금지해서 쓰지 않습니다.
      대신 화면의 "구글 뉴스 ↗" 링크로 직접 열어 봅니다.
    - 아시아경제·MBC: robots.txt가 일반 프로그램의 접근을 막고 있어서 뺐습니다.
    - 네이버: 뉴스 페이지는 자동 수집 금지라 공식 검색 API(NAVER_QUERIES)만 씁니다.

    (언론사 이름, RSS 주소, 항상 붙일 분류)

NAVER_QUERIES
    분류마다 네이버·구글 뉴스에서 찾아볼 검색어. 화면의 '네이버 뉴스 ↗', '구글 뉴스 ↗' 링크와
    (내 컴퓨터에서 실행할 때) '네이버 검색' 탭에 씁니다. 네이버 검색 결과는 약관(특약 2.1)에 따라
    우리 목록과 섞지 않고, 탭을 열 때만 받아 그대로 보여 주며 저장하지 않습니다.
"""

POL, ECO, SOC, WORLD = ["정치"], ["경제"], ["사회"], ["월드"]

FEEDS = [
    # ── 통신사 ──
    ("연합뉴스", "https://www.yna.co.kr/rss/news.xml", []),
    ("연합뉴스", "https://www.yna.co.kr/rss/politics.xml", POL),
    ("연합뉴스", "https://www.yna.co.kr/rss/northkorea.xml", POL),
    ("연합뉴스", "https://www.yna.co.kr/rss/economy.xml", ECO),
    ("연합뉴스", "https://www.yna.co.kr/rss/market.xml", ECO),
    ("연합뉴스", "https://www.yna.co.kr/rss/industry.xml", ECO),
    ("연합뉴스", "https://www.yna.co.kr/rss/society.xml", SOC),
    ("연합뉴스", "https://www.yna.co.kr/rss/health.xml", []),
    ("연합뉴스", "https://www.yna.co.kr/rss/international.xml", WORLD),
    ("연합인포맥스", "https://news.einfomax.co.kr/rss/allArticle.xml", ECO),
    ("연합뉴스TV", "https://www.yonhapnewstv.co.kr/category/news/politics/feed/", POL),
    ("연합뉴스TV", "https://www.yonhapnewstv.co.kr/category/news/economy/feed/", ECO),
    ("연합뉴스TV", "https://www.yonhapnewstv.co.kr/category/news/society/feed/", SOC),
    ("연합뉴스TV", "https://www.yonhapnewstv.co.kr/category/news/international/feed/", WORLD),
    ("뉴시스", "https://www.newsis.com/RSS/sokbo.xml", []),
    ("뉴시스", "https://www.newsis.com/RSS/politics.xml", POL),
    ("뉴시스", "https://www.newsis.com/RSS/society.xml", SOC),
    ("뉴시스", "https://newsis.com/RSS/economy.xml", ECO),
    ("뉴시스", "https://newsis.com/RSS/bank.xml", ECO),
    ("뉴시스", "https://www.newsis.com/RSS/industry.xml", ECO),
    ("뉴시스", "https://www.newsis.com/RSS/international.xml", WORLD),
    # ── 종합일간지 ──
    ("조선일보", "https://www.chosun.com/arc/outboundfeeds/rss/category/politics/?outputType=xml", POL),
    ("조선일보", "https://www.chosun.com/arc/outboundfeeds/rss/category/national/?outputType=xml", SOC),
    ("조선일보", "https://www.chosun.com/arc/outboundfeeds/rss/category/economy/?outputType=xml", ECO),
    ("조선일보", "https://www.chosun.com/arc/outboundfeeds/rss/category/international/?outputType=xml", WORLD),
    ("조선비즈", "https://biz.chosun.com/arc/outboundfeeds/rss/?outputType=xml", ECO),
    ("동아일보", "https://rss.donga.com/politics.xml", POL),
    ("동아일보", "https://rss.donga.com/economy.xml", ECO),
    ("동아일보", "https://rss.donga.com/international.xml", WORLD),
    ("경향신문", "https://www.khan.co.kr/rss/rssdata/politic_news.xml", POL),
    ("경향신문", "https://www.khan.co.kr/rss/rssdata/society_news.xml", SOC),
    ("경향신문", "https://www.khan.co.kr/rss/rssdata/economy_news.xml", ECO),
    ("경향신문", "https://www.khan.co.kr/rss/rssdata/kh_world.xml", WORLD),
    ("국민일보", "https://www.kmib.co.kr/rss/data/kmibPolRss.xml", POL),
    ("국민일보", "https://www.kmib.co.kr/rss/data/kmibSocRss.xml", SOC),
    ("국민일보", "https://www.kmib.co.kr/rss/data/kmibEcoRss.xml", ECO),
    ("국민일보", "https://www.kmib.co.kr/rss/data/kmibIntRss.xml", WORLD),
    ("세계일보", "https://www.segye.com/Articles/RSSList/segye_politic.xml", POL),
    ("세계일보", "https://www.segye.com/Articles/RSSList/segye_society.xml", SOC),
    ("세계일보", "https://www.segye.com/Articles/RSSList/segye_economy.xml", ECO),
    ("세계일보", "https://www.segye.com/Articles/RSSList/segye_international.xml", WORLD),
    ("서울신문", "https://www.seoul.co.kr/xml/rss/rss_politics.xml", POL),
    ("서울신문", "https://www.seoul.co.kr/xml/rss/rss_society.xml", SOC),
    ("서울신문", "https://www.seoul.co.kr/xml/rss/rss_economy.xml", ECO),
    ("노컷뉴스", "https://rss.nocutnews.co.kr/category/politics.xml", POL),
    ("노컷뉴스", "https://rss.nocutnews.co.kr/category/society.xml", SOC),
    ("노컷뉴스", "https://rss.nocutnews.co.kr/category/economy.xml", ECO),
    ("노컷뉴스", "https://rss.nocutnews.co.kr/category/world.xml", WORLD),
    ("오마이뉴스", "https://rss.ohmynews.com/rss/politics.xml", POL),
    ("오마이뉴스", "https://rss.ohmynews.com/rss/society.xml", SOC),
    ("오마이뉴스", "https://rss.ohmynews.com/rss/economy.xml", ECO),
    ("프레시안", "https://www.pressian.com/api/v3/site/rss/news", []),
    ("데일리한국", "https://daily.hankooki.com/rss/allArticle.xml", []),
    # ── 방송 ──
    ("SBS", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=01", POL),
    ("SBS", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=02", ECO),
    ("SBS", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=03", SOC),
    ("SBS", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=07", []),
    ("SBS", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=08", WORLD),
    # ── 경제지 ──
    ("한국경제", "https://www.hankyung.com/feed/politics", POL),
    ("한국경제", "https://www.hankyung.com/feed/society", SOC),
    ("한국경제", "https://www.hankyung.com/feed/economy", ECO),
    ("한국경제", "https://www.hankyung.com/feed/finance", ECO),
    ("한국경제", "https://www.hankyung.com/feed/realestate", ECO),
    ("한국경제", "https://www.hankyung.com/feed/it", ECO),
    ("한국경제", "https://www.hankyung.com/feed/international", WORLD),
    ("매일경제", "https://www.mk.co.kr/rss/30000001/", []),
    ("매일경제", "https://www.mk.co.kr/rss/30200030/", POL),
    ("매일경제", "https://www.mk.co.kr/rss/50400012/", SOC),
    ("매일경제", "https://www.mk.co.kr/rss/30100041/", ECO),
    ("매일경제", "https://www.mk.co.kr/rss/50200011/", ECO),
    ("매일경제", "https://www.mk.co.kr/rss/50300009/", ECO),
    ("매일경제", "https://www.mk.co.kr/rss/30300018/", WORLD),
    ("서울경제", "https://www.sedaily.com/rss/finance", ECO),
    ("서울경제", "https://www.sedaily.com/rss/economy", ECO),
    ("머니투데이", "https://rss.mt.co.kr/mt_news.xml", []),
    ("이데일리", "http://rss.edaily.co.kr/edaily_news.xml", []),
    ("이데일리", "http://rss.edaily.co.kr/stock_news.xml", ECO),
    ("이데일리", "http://rss.edaily.co.kr/economy_news.xml", ECO),
    ("파이낸셜뉴스", "https://www.fnnews.com/rss/r20/fn_realnews_all.xml", []),
    ("헤럴드경제", "https://biz.heraldcorp.com/rss/google/politics", POL),
    ("헤럴드경제", "https://biz.heraldcorp.com/rss/google/society", SOC),
    ("헤럴드경제", "https://biz.heraldcorp.com/rss/google/economy", ECO),
    ("헤럴드경제", "https://biz.heraldcorp.com/rss/google/finance", ECO),
    ("헤럴드경제", "https://biz.heraldcorp.com/rss/google/world", WORLD),
    ("아주경제", "https://www.ajunews.com/rss/politics.xml", POL),
    ("아주경제", "https://www.ajunews.com/rss/society.xml", SOC),
    ("아주경제", "https://www.ajunews.com/rss/economy.xml", ECO),
    ("이투데이", "https://rss.etoday.co.kr/eto/etoday_news_all.xml", []),
    ("뉴스토마토", "http://www.newstomato.com/rss/", []),
    # ── IT · 산업 ──
    ("전자신문", "https://rss.etnews.com/Section901.xml", ECO),
    ("아이뉴스24", "https://www.inews24.com/rss/news_economy.xml", ECO),
    ("지디넷코리아", "https://feeds.feedburner.com/zdkorea", []),
    ("블로터", "https://www.bloter.net/rss/allArticle.xml", []),
    # ── 공시 원문 ──
    ("DART 공시", "https://dart.fss.or.kr/api/todayRSS.xml", ["공시"]),
]

# 네이버 검색 API(선택): 분류마다 한 단어로 최신순 검색. 결과는 '네이버 검색' 탭에 그대로 표시.
NAVER_QUERIES = {
    "속보": "속보", "단독": "단독",
    "정치": "정치", "경제": "경제", "생활": "물가", "사회": "사회", "월드": "국제",
    "공시": "공시", "실적": "실적 발표", "증자": "유상증자", "자사주": "자사주", "특징주": "특징주",
    "수급": "외국인 순매수", "금리": "금리", "환율": "환율", "지수": "코스피", "계약": "공급계약",
    "목표가": "목표주가", "세계최초": "세계 최초",
}
