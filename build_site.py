"""뉴스 레이더 사이트(GitHub Pages)용 파일을 만듭니다. GitHub Actions가 자동으로 실행합니다(15분마다 예약, 실제로는 보통 30분~1시간 간격).

    python build_site.py --out _site --site-url https://내도메인/news

1) 지금 올라가 있는 사이트의 data/state.json을 받아 이어서 모읍니다
   (바뀐 피드만 다시 받고, 기사를 처음 본 시각도 그대로 유지).
2) 언론사 RSS와 DART 공시를 모읍니다.
3) 환경변수 ANTHROPIC_API_KEY가 있으면 하루 3번(한국 시간 7시·12시·18시가 지난 뒤 첫 실행)
   AI 브리핑을 만듭니다. 키가 없으면 이 단계는 건너뜁니다.
4) out 폴더에 index.html, static/, data/*.json 을 씁니다.

내 컴퓨터에서 미리 보기:  python build_site.py --out _site && python -m http.server -d _site 8800
"""

import argparse
import json
import os
import shutil
import tempfile
import time
from datetime import datetime, timedelta

import news

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(ROOT, "static")
BRIEF_HOURS = (7, 12, 18)   # 한국 시간
BRIEF_MAX_AGE = 36 * 3600   # 이보다 오래된 브리핑은 내림


def fetch_json(url):
    try:
        sep = "&" if "?" in url else "?"
        data, _, _, _ = news.http_get(url + sep + "t=%d" % time.time(), timeout=20, max_bytes=40_000_000)
        return json.loads(data.decode("utf-8"))
    except Exception as e:
        print("  - %s 없음 (%s)" % (url.rsplit("/", 1)[-1], str(e)[:80]))
        return None


def brief_slot(now_kst):
    """하루를 7시·12시·18시로 나눈 구간. 구간이 바뀌면 브리핑을 새로 만듭니다."""
    h = now_kst.hour
    if h < BRIEF_HOURS[0]:
        return "%s-%02d" % (now_kst.date() - timedelta(days=1), BRIEF_HOURS[-1])
    return "%s-%02d" % (now_kst.date(), max(x for x in BRIEF_HOURS if x <= h))


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(path)


def make_brief(store, work, prev, mode):
    """반환: 사이트에 올릴 브리핑(dict) 또는 None"""
    brief = prev if (prev and prev.get("text")) else None
    slot = brief_slot(datetime.now(news.KST))
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    want = mode == "force" or (mode == "auto" and (not brief or brief.get("slot") != slot))
    if mode == "off" or not want:
        pass
    elif not has_key:
        print("AI 브리핑: API 키가 없어 건너뜀 (저장소 Secrets에 ANTHROPIC_API_KEY를 넣으면 켜짐)")
    else:
        from ai import AIService  # 키가 있을 때만 AI 라이브러리를 불러옴

        print("AI 브리핑 만드는 중 (%s)…" % slot)
        new, err = AIService(work, store).brief_once(hours=12)
        if new:
            new["slot"] = slot
            brief = new
            u = new.get("usage") or {}
            print("  완료 · 입력 %s 토큰, 출력 %s 토큰" % (u.get("input"), u.get("output")))
        else:
            print("  실패 (이전 브리핑 유지):", err)
    if brief and time.time() - brief.get("at", 0) > BRIEF_MAX_AGE:
        brief = None
    return brief


def main():
    ap = argparse.ArgumentParser(description="뉴스 레이더 사이트 만들기")
    ap.add_argument("--out", default="_site", help="사이트 파일을 쓸 폴더")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", ""), help="지난 상태를 이어받을 사이트 주소")
    ap.add_argument("--brief", choices=["auto", "force", "off"], default=os.environ.get("BRIEF_MODE") or "auto",
                    help="AI 브리핑: auto=하루 3번, force=지금 새로, off=안 만듦")
    args = ap.parse_args()
    site = args.site_url.rstrip("/")
    out = os.path.abspath(args.out)

    work = tempfile.mkdtemp(prefix="newsradar-")  # 수집 캐시용 임시 폴더 (사이트에 올라가지 않음)
    store = news.NewsStore(work)
    prev_brief = None
    if site:
        print("이전 상태 받는 중:", site)
        prev = fetch_json(site + "/data/state.json")
        if prev and store.import_state(prev):
            print("  - 기사 %d건 이어받음" % len(store.items))
        meta = fetch_json(site + "/data/meta.json") or {}
        if meta.get("brief_at"):
            prev_brief = fetch_json(site + "/data/brief.json")

    store.refresh(force=True)
    brief = make_brief(store, work, prev_brief, args.brief)

    # ── 사이트 파일 쓰기 ──
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(STATIC, os.path.join(out, "static"), ignore=shutil.ignore_patterns("index.html", ".*"))
    shutil.copy(os.path.join(STATIC, "index.html"), os.path.join(out, "index.html"))
    open(os.path.join(out, ".nojekyll"), "w").close()
    if site:  # 구글이 찾아오도록 사이트맵 (Search Console에 sitemap.xml 주소를 등록)
        lastmod = datetime.now(news.KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")
        with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    "  <url><loc>%s/</loc><lastmod>%s</lastmod><changefreq>hourly</changefreq></url>\n"
                    "</urlset>\n" % (site.replace("http://", "https://", 1), lastmod))  # 늘 https 주소로
    data_dir = os.path.join(out, "data")
    os.makedirs(data_dir)

    full = store.full_state()
    sizes = {"state.json": write_json(os.path.join(data_dir, "state.json"), full)}  # 다음 수집이 이어받을 상태
    view = {k: v for k, v in full.items() if k != "state"}
    view["items"] = [{k: v for k, v in it.items() if k != "desc"} for it in full["items"]]
    sizes["news.json"] = write_json(os.path.join(data_dir, "news.json"), view)       # 화면용 (가볍게)
    sizes["desc.json"] = write_json(os.path.join(data_dir, "desc.json"),             # 기사 첫 문장 (필요할 때만)
                                    {it["id"]: it["desc"] for it in full["items"] if it.get("desc")})
    if brief:
        sizes["brief.json"] = write_json(os.path.join(data_dir, "brief.json"), brief)
    write_json(os.path.join(data_dir, "meta.json"), {
        "updated_at": full["updated_at"], "brief_at": brief["at"] if brief else 0, "items": len(full["items"]),
    })
    st = full["status"]
    print("사이트 완성: %s" % out)
    print("  - 언론사 %d곳, 피드 %d/%d 정상, 기사 %d건, 주요 뉴스 %d개" % (
        st["outlets"], st["feeds_ok"], st["feeds_total"], st["items"], len(full["hot"])))
    print("  - " + ", ".join("%s %.0fKB" % (k, v / 1024) for k, v in sizes.items()))
    shutil.rmtree(work, ignore_errors=True)
    if st["feeds_ok"] == 0:
        raise SystemExit("피드를 하나도 받지 못했습니다. 네트워크를 확인하세요.")


if __name__ == "__main__":
    main()
