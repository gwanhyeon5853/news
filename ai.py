"""Claude로 뉴스 브리핑 · 기사 분석 · 질문 답변.

API 키는 (1) 화면의 설정에서 저장한 키(data/config.json) 또는
(2) 환경변수 ANTHROPIC_API_KEY (GitHub Actions에서는 저장소 Secrets), (3) `ant auth login` 프로필 순서로 찾습니다.
키가 없으면 AI 기능만 꺼지고 뉴스 기능은 그대로 동작합니다.

AI에는 언론사 RSS로 모은 기사만 줍니다. 네이버 검색 결과는 약관상 그대로 보여 주기만 하고 AI에 넣지 않습니다.
"""

import os
import threading
import time
from datetime import datetime

import config
from news import KST, MAJOR_MIN, fetch_article_text

try:
    import anthropic
except ImportError:  # AI 라이브러리가 없어도 서버는 동작
    anthropic = None

MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM_EDITOR = """당신은 매일 한국 뉴스를 정리해 주는 시니어 뉴스 에디터입니다.
사용자는 바쁜 직장인으로, 이 정리 하나만 보고 오늘 꼭 알아야 할 뉴스(정치·경제·생활·사회·세계)를 파악하려 합니다.

규칙:
- <headlines> 안의 뉴스만 근거로 씁니다. 목록에 없는 수치·사실·전망을 지어내지 않습니다.
- 문장이나 항목 끝에 근거가 된 뉴스 번호를 [12]처럼 붙입니다. 여러 개면 [3][15]처럼 씁니다.
- 같은 사건을 다룬 여러 기사는 하나로 묶고, 여러 언론이 함께 다룬('N곳 보도') 이슈를 더 중요하게 다룹니다.
- 요금·교통·날씨·재난·서비스 장애·제도 변경처럼 생활에 바로 영향을 주는 소식은 빠뜨리지 말고 짚어 줍니다.
- 정치 뉴스는 어느 한쪽 입장에 치우치지 않게 사실 위주로 씁니다.
- 한국어 마크다운으로 간결하게 씁니다. 소제목은 '## ', 항목은 '- ', 강조는 **굵게**만 씁니다. 표와 이모지는 쓰지 않습니다.
- 특정 종목의 매수·매도를 권하지 않습니다."""

SYSTEM_ANALYST = """당신은 뉴스 하나를 바쁜 독자가 30초 안에 이해하도록 정리하는 해설 기자입니다.

규칙:
- 기사에 있는 내용과 당신의 해석을 구분합니다. 기사에 없는 사실은 지어내지 말고, 추정이면 '추정'이라고 밝힙니다.
- 정치 뉴스는 어느 한쪽 입장에 치우치지 않게 씁니다.
- 특정 종목의 매수·매도를 권하지 않습니다.
- 한국어 마크다운으로 간결하게 씁니다. 소제목은 '## ', 항목은 '- ', 강조는 **굵게**만 씁니다. 표와 이모지는 쓰지 않습니다."""

BRIEF_INSTRUCTIONS = """{scope} 뉴스를 바탕으로 브리핑을 아래 구성으로 작성해 주세요. 근거 뉴스 번호를 꼭 달아 주세요.

## 한눈에 보기
오늘 세상이 어떻게 돌아가는지 3문장 이내로.

## 꼭 알아야 할 뉴스
가장 중요한 뉴스 5~7개를 중요한 순서대로. 각 항목은 '- **제목** — 1~2문장 설명 [번호]' 형식.

## 정치
## 경제·시장
## 생활·사회
요금·교통·날씨·재난·서비스 장애·제도 변경처럼 생활에 영향을 주는 소식과 주요 사건·사고.

## 세계

## 체크포인트
앞으로 확인할 일정이나 변수 3개.

뉴스가 없어 쓸 내용이 없는 섹션은 통째로 생략하세요. '꼭 알아야 할 뉴스' 외의 섹션은 2~4개 항목으로 짧게 씁니다.{focus}"""

ANALYZE_INSTRUCTIONS = """아래 기사를 분석해 주세요.

<article>
제목: {title}
출처: {source}
시각: {time}
분류: {tags}
{body_label}:
{body}
</article>
{related}
다음 구성으로 써 주세요.

## 3줄 요약
- 세 개의 항목으로 핵심만.

## 왜 중요한가
이 뉴스가 우리 생활·경제·사회에 어떤 의미인지 2~3문장.

## 시장 영향
경제·기업 뉴스일 때만 씁니다. 첫 줄에 **호재**, **악재**, **중립**, **불확실** 중 하나를 고르고 이유를 1~2문장으로. 해당 없으면 이 섹션은 생략.

## 더 확인할 점
이 뉴스와 관련해 추가로 확인할 것 2~3개."""

ASK_INSTRUCTIONS = """질문: {question}

<headlines>의 뉴스만 근거로 답하고, 근거 뉴스 번호를 [번호]로 달아 주세요.
관련 뉴스가 목록에 없으면 없다고 솔직하게 말해 주세요. 답은 필요한 만큼만 짧게."""


def _fmt_time(ts):
    return datetime.fromtimestamp(ts, KST).strftime("%m/%d %H:%M")


class AIService:
    def __init__(self, data_dir, store):
        self.data_dir = data_dir
        self.store = store
        self.lock = threading.Lock()
        self._client = None
        self._client_key = object()
        self.brief_cache = {}     # (tag, hours) -> {"at", "text", "refs"}
        self.analysis_cache = {}  # item id -> text
        self.ctx_cache = {}       # (tag, hours) -> {"at", "text", "refs"}

    # ── 설정 · 인증 ──
    @staticmethod
    def _read_config():
        return config.read()

    def save_key(self, key):
        config.update(api_key=(key or "").strip())
        with self.lock:
            self._client_key = object()  # 다음 호출 때 클라이언트를 새로 만듦

    def _credential_source(self):
        if self._read_config().get("api_key"):
            return "config"
        if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            return "env"
        cfg_dir = os.environ.get("ANTHROPIC_CONFIG_DIR") or os.path.expanduser("~/.config/anthropic")
        if os.path.isdir(cfg_dir) and os.listdir(cfg_dir):
            return "profile"
        return None

    def status(self):
        src = self._credential_source() if anthropic else None
        key = self._read_config().get("api_key", "")
        return {
            "sdk": anthropic is not None,
            "available": anthropic is not None and src is not None,
            "source": src,
            "key_hint": ("…" + key[-4:]) if key else "",
            "model": MODEL,
        }

    def _get_client(self):
        key = self._read_config().get("api_key")
        with self.lock:
            if self._client is None or self._client_key != key:
                # 저장된 키가 없으면 SDK가 환경변수나 `ant auth login` 프로필을 찾음
                self._client = anthropic.Anthropic(api_key=key, timeout=300.0) if key else anthropic.Anthropic(timeout=300.0)
                self._client_key = key
            return self._client

    # ── 헤드라인 묶음 만들기 ──
    def _headline_context(self, tag, hours, limit=200):
        ck = (tag or "", hours)
        cached = self.ctx_cache.get(ck)
        # 10분 동안은 같은 묶음을 재사용 → 같은 질문 반복 시 프롬프트 캐시가 적중
        if cached and time.time() - cached["at"] < 600:
            return cached
        now = time.time()
        items = self.store.all_items()
        hot_ids = set()
        for h in self.store.hot:
            hot_ids.update(h.get("ids", []))
        pool = []
        dart_count = 0
        for it in items:
            if now - it["ts"] > hours * 3600:
                continue
            if tag == "주요":
                if it.get("cross", 0) < MAJOR_MIN:
                    continue
            elif tag and tag not in it["tags"]:
                continue
            if it.get("dart"):
                if tag != "공시" or dart_count >= 40:
                    continue
                dart_count += 1
            age_h = (now - it["ts"]) / 3600
            score = 3.0 - age_h / max(hours, 1) * 2
            score += 3 if "속보" in it["tags"] else 0
            score += 2 if "단독" in it["tags"] else 0
            score += 4 if it["id"] in hot_ids else 0
            score += min(it.get("cross", 0), 8) * 0.5  # 여러 곳이 보도한 기사일수록 중요
            score += 1 if "생활" in it["tags"] else 0
            pool.append((score, it))
        pool.sort(key=lambda x: x[0], reverse=True)
        # 같은 소식은 대표 기사 하나만 (토큰 절약 + 다양한 이슈 포함)
        chosen, seen_groups = [], set()
        for _, it in pool:
            g = it.get("cl")
            if g and g in seen_groups:
                continue
            if g:
                seen_groups.add(g)
            chosen.append(it)
            if len(chosen) >= limit:
                break
        chosen.sort(key=lambda x: x["ts"], reverse=True)
        lines, refs = [], {}
        for n, it in enumerate(chosen, 1):
            desc = (it.get("desc") or "")[:90]
            cross = " | %d곳 보도" % it["cross"] if it.get("cross", 0) >= 2 else ""
            line = "[%d] %s | %s | %s%s | %s" % (n, _fmt_time(it["ts"]), it["source"], "·".join(it["tags"]), cross,
                                                it["title"])
            if desc and not it.get("dart"):
                line += " — " + desc
            lines.append(line)
            refs[n] = {"id": it["id"], "title": it["title"], "link": it["link"], "source": it["source"]}
        text = "<headlines>\n" + "\n".join(lines) + "\n</headlines>"
        ctx = {"at": now, "text": text, "refs": refs, "count": len(chosen)}
        self.ctx_cache[ck] = ctx
        return ctx

    # ── Claude 호출 (스트리밍) ──
    def _stream(self, system, user_text, effort):
        """텍스트 조각을 차례로 내보내는 제너레이터. 오류는 {'type':'error'} 이벤트로 바꿉니다."""
        client = self._get_client()
        kwargs = dict(
            model=MODEL,
            max_tokens=64000,
            system=system,
            output_config={"effort": effort},
            messages=[{"role": "user", "content": user_text}],
        )
        yielded = False
        use_fallback = True
        while True:
            try:
                if use_fallback:
                    # 안전 분류기가 거절하면 서버가 다른 모델로 자동 재시도
                    ctx = client.beta.messages.stream(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
                else:
                    ctx = client.messages.stream(**kwargs)
                with ctx as stream:
                    for text in stream.text_stream:
                        yielded = True
                        yield {"type": "text", "text": text}
                    final = stream.get_final_message()
                if final.stop_reason == "refusal":
                    yield {"type": "error", "text": "AI가 이 요청에 답하지 않았습니다. 다른 기사나 질문으로 시도해 보세요."}
                    return
                if final.stop_reason == "max_tokens":
                    yield {"type": "text", "text": "\n\n(답변이 길어 중간에 끊겼습니다.)"}
                u = final.usage
                yield {"type": "done", "usage": {
                    "input": u.input_tokens, "output": u.output_tokens,
                    "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
                }}
                return
            except anthropic.AuthenticationError:
                yield {"type": "error", "text": "API 키가 올바르지 않습니다. 설정에서 키를 다시 확인해 주세요."}
                return
            except anthropic.PermissionDeniedError:
                yield {"type": "error", "text": "이 API 키로는 해당 모델을 쓸 권한이 없습니다."}
                return
            except anthropic.RateLimitError:
                yield {"type": "error", "text": "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요."}
                return
            except anthropic.BadRequestError as e:
                msg = str(getattr(e, "message", e))
                if use_fallback and not yielded and "fallback" in msg.lower():
                    use_fallback = False  # 계정에서 fallbacks 기능을 못 쓰면 기본 방식으로 재시도
                    continue
                if "credit" in msg.lower():
                    yield {"type": "error", "text": "API 크레딧이 부족합니다. console.anthropic.com에서 충전해 주세요."}
                else:
                    yield {"type": "error", "text": "요청 오류: " + msg[:200]}
                return
            except anthropic.APIStatusError as e:
                yield {"type": "error", "text": "AI 서버 오류(%s). 잠시 후 다시 시도해 주세요." % (e.status_code,)}
                return
            except anthropic.APIConnectionError:
                yield {"type": "error", "text": "AI 서버에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요."}
                return
            except TypeError as e:
                # 인증 정보가 전혀 없을 때 SDK가 요청 전에 내는 오류
                if "auth" in str(e).lower() or "api_key" in str(e).lower():
                    yield {"type": "error", "text": "API 키가 설정되지 않았습니다. 설정에서 키를 입력해 주세요."}
                else:
                    yield {"type": "error", "text": "AI 호출 오류: " + str(e)[:200]}
                return

    def _guard(self):
        if anthropic is None:
            return {"type": "error", "text": "AI 라이브러리(anthropic)가 설치되지 않았습니다. 뉴스보기.command로 실행하면 자동 설치됩니다."}
        if not self._credential_source():
            return {"type": "error", "text": "API 키가 없습니다. 설정(⚙)에서 Claude API 키를 입력해 주세요."}
        return None

    # ── 기능 1: 브리핑 ──
    def brief(self, tag, hours, force=False, cached_only=False):
        key = (tag or "", hours)
        cached = self.brief_cache.get(key)
        if cached and (cached_only or (not force and time.time() - cached["at"] < 900)):
            yield {"type": "refs", "refs": cached["refs"]}
            yield {"type": "text", "text": cached["text"]}
            yield {"type": "done", "cached": True, "at": int(cached["at"])}
            return
        if cached_only:
            yield {"type": "done", "empty": True}
            return
        err = self._guard()
        if err:
            yield err
            return
        ctx = self._headline_context(tag, hours)
        if ctx["count"] == 0:
            yield {"type": "error", "text": "해당 조건의 뉴스가 아직 없습니다."}
            return
        yield {"type": "refs", "refs": ctx["refs"]}
        yield {"type": "status", "text": "Claude가 뉴스 %d건을 읽고 있어요…" % ctx["count"]}
        scope = "최근 %d시간 동안의 %s" % (hours, ("'%s' 분야" % tag) if tag else "주요")
        focus = ("\n\n이번 브리핑은 '%s' 분야 중심입니다. 그 주제에 맞게 섹션 구성을 조정해도 됩니다." % tag) if tag else ""
        system = [
            {"type": "text", "text": SYSTEM_EDITOR},
            {"type": "text", "text": ctx["text"], "cache_control": {"type": "ephemeral"}},
        ]
        parts = []
        ok = False
        for ev in self._stream(system, BRIEF_INSTRUCTIONS.format(scope=scope, focus=focus), effort="medium"):
            if ev["type"] == "text":
                parts.append(ev["text"])
            if ev["type"] == "done":
                ok = True
            yield ev
        if ok and parts:
            self.brief_cache[key] = {"at": time.time(), "text": "".join(parts), "refs": ctx["refs"]}

    def brief_once(self, hours=12):
        """사이트 빌드용: 전체 브리핑을 한 번 만들어 돌려줌. 반환: (dict 또는 None, 오류 문구)"""
        parts, refs, usage, err = [], {}, None, None
        for ev in self.brief("", hours, force=True):
            if ev["type"] == "refs":
                refs = ev["refs"]
            elif ev["type"] == "text":
                parts.append(ev["text"])
            elif ev["type"] == "error":
                err = ev["text"]
            elif ev["type"] == "done":
                usage = ev.get("usage")
        if err or not parts:
            return None, err or "빈 응답"
        return {"at": int(time.time()), "hours": hours, "model": MODEL, "text": "".join(parts),
                "refs": {str(k): v for k, v in refs.items()}, "usage": usage}, None

    # ── 기능 2: 기사 하나 분석 ──
    def analyze(self, item_id, force=False):
        item = self.store.get(item_id)
        if not item:
            yield {"type": "error", "text": "기사를 찾을 수 없습니다. 목록을 새로고침해 주세요."}
            return
        if not force and item_id in self.analysis_cache:
            yield {"type": "text", "text": self.analysis_cache[item_id]}
            yield {"type": "done", "cached": True}
            return
        err = self._guard()
        if err:
            yield err
            return
        body, label = "", "본문"
        if not item.get("dart"):
            yield {"type": "status", "text": "기사 본문을 불러오는 중…"}
            try:
                body = fetch_article_text(item["link"])
            except Exception:
                body = ""
        if len(body) < 150:
            body = item.get("desc") or "(요약 없음)"
            label = "본문을 가져오지 못해 제목과 짧은 요약만 있음. 분석 첫 줄에 이 사실을 밝힐 것"
        sibs = self.store.siblings(item_id)
        related = ""
        if sibs:
            related = "\n<related>\n같은 소식을 다룬 다른 언론사 기사 제목:\n" + "\n".join(
                "- %s: %s" % (s["source"], s["title"]) for s in sibs) + "\n</related>\n"
        yield {"type": "status", "text": "Claude가 기사를 분석하고 있어요…"}
        prompt = ANALYZE_INSTRUCTIONS.format(
            title=item["title"], source=item["source"], time=_fmt_time(item["ts"]),
            tags=", ".join(item["tags"]), body_label=label, body=body, related=related,
        )
        parts, ok = [], False
        for ev in self._stream(SYSTEM_ANALYST, prompt, effort="low"):
            if ev["type"] == "text":
                parts.append(ev["text"])
            if ev["type"] == "done":
                ok = True
            yield ev
        if ok and parts:
            self.analysis_cache[item_id] = "".join(parts)

    # ── 기능 3: 뉴스에 대해 질문 ──
    def ask(self, question, tag, hours):
        question = (question or "").strip()[:500]
        if not question:
            yield {"type": "error", "text": "질문을 입력해 주세요."}
            return
        err = self._guard()
        if err:
            yield err
            return
        ctx = self._headline_context(tag, hours)
        yield {"type": "refs", "refs": ctx["refs"]}
        yield {"type": "status", "text": "뉴스 %d건에서 답을 찾는 중…" % ctx["count"]}
        system = [
            {"type": "text", "text": SYSTEM_EDITOR},
            {"type": "text", "text": ctx["text"], "cache_control": {"type": "ephemeral"}},
        ]
        for ev in self._stream(system, ASK_INSTRUCTIONS.format(question=question), effort="low"):
            yield ev
