# AI API · 약관 · 개발 주의사항 정리

뉴스 레이더에 AI(Claude·ChatGPT)를 붙일 때와, 뉴스를 모아 보여 줄 때 알아야 할 것을 정리했습니다.
2026년 12월 기준이며, 약관과 가격은 바뀔 수 있으니 중요한 결정 전에는 맨 아래 출처에서 원문을 확인하세요.

## 한눈에 보기

- **로그인 아이디·비밀번호는 누구에게도(Claude 포함) 주면 안 됩니다.** Anthropic과 OpenAI 약관 모두 계정 공유를 금지합니다.
- **AI를 사이트에 붙이려면 'API 키'가 필요합니다.** Claude Pro나 ChatGPT Plus 같은 구독과는 별개이고, 쓴 만큼 따로 결제합니다.
- **이 사이트의 AI 브리핑 예상 비용**은 1번에 약 200~350원, 하루 3번이면 한 달 약 2~3만 원입니다(Claude Opus 5.5 기준 추정).
- **키는 GitHub Secrets나 내 컴퓨터 설정에만** 넣습니다. 코드, 화면, 채팅에는 절대 넣지 않습니다.
- **뉴스 링크 자체는 저작권 침해가 아닙니다**(대법원 2021. 9. 9. 2017도19025 전원합의체). 이 사이트는 언론사 원문 링크와 제목, RSS 첫 문장만 보여 줍니다.

## 1. 로그인 정보를 주면 안 되는 이유

- **약관 위반**
  - Anthropic 소비자 약관과 OpenAI 이용약관 모두 계정 정보 공유를 금지합니다. OpenAI 약관 원문은 "You may not share your account credentials"입니다.
  - Anthropic은 2026년 2월, 다른 프로그램이 Claude.ai 로그인이나 Free·Pro·Max 구독 자격으로 Claude를 쓰게 하는 것도 허용하지 않는다고 밝혔습니다. 구독을 API처럼 쓸 수는 없다는 뜻입니다.
- **보안**: 비밀번호가 한 번 다른 곳에 적히면 지울 수 없습니다. 대신 **API 키**는 언제든 지우고 새로 만들 수 있어서 안전합니다.

## 2. 구독과 API는 다릅니다

| | 구독 (Claude Pro, ChatGPT Plus) | API |
|---|---|---|
| 쓰는 곳 | claude.ai, chatgpt.com 웹·앱 | 내가 만든 프로그램·사이트 |
| 결제 | 월 정액 | 쓴 만큼 (토큰 단위) |
| 이 사이트에 연결 | ✗ | ✓ |

ChatGPT Plus와 OpenAI API는 결제가 따로입니다(OpenAI 도움말). Claude도 마찬가지로, API는 **Claude Console**(console.anthropic.com)에서 따로 결제합니다.

## 3. API 키 받는 법

### Claude (이 사이트가 쓰는 것)

1. <https://console.anthropic.com> 에 가입하고 로그인합니다. claude.ai 계정과는 별개입니다.
2. **Billing**에서 크레딧을 충전합니다. 무료 사용량은 없고 최소 5달러부터 충전할 수 있습니다.
3. **API Keys → Create Key**로 키를 만듭니다. **키는 만들 때 한 번만 보이니** 바로 복사하세요.
4. 키를 넣는 곳:
   - **사이트**(gwanhyeon.kr/news): GitHub 저장소 → Settings → Secrets and variables → Actions → New repository secret. Name은 `ANTHROPIC_API_KEY`, Secret에는 키를 넣습니다. 그러면 하루 3번 AI 브리핑이 첫 화면에 나옵니다.
   - **내 컴퓨터 앱**(`뉴스보기.command`): ⚙ 설정 → AI에 붙여 넣습니다. 이 컴퓨터의 `data/config.json`에만 저장됩니다.

### ChatGPT (OpenAI)

- <https://platform.openai.com> 에서 결제를 등록하고 API Keys에서 키를 만듭니다. ChatGPT 구독과 결제는 별개입니다.
- 지금 이 사이트 코드는 Claude용입니다. ChatGPT를 쓰려면 코드를 고쳐야 하니, 원하면 말씀해 주세요.

### 키 다루기 원칙

- **브라우저에서 돌아가는 코드(화면)에 키를 넣지 않습니다.** 누구나 볼 수 있기 때문입니다. OpenAI 키 안전 수칙도 같은 내용입니다.
- 키가 새어 나간 것 같으면 콘솔에서 **바로 삭제**하고 새로 만드세요.
- 콘솔에서 **월 사용 한도**를 정해 두면 요금 폭탄을 막을 수 있습니다.

## 4. 요금

### API 가격 (100만 토큰당)

| 모델 | 입력 | 출력 |
|---|---|---|
| Claude Opus 5.5 (이 사이트 기본값) | $4 | $20 |
| Claude Sonnet 5.5 | $2 | $10 |
| Claude Haiku 5.5 | $0.10 | $0.50 |
| OpenAI gpt-5.5 | $5 | $30 |
| OpenAI gpt-5.4-mini | $0.75 | $4.50 |

- Claude는 급하지 않은 작업을 모아 보내는 Batch로 쓰면 50% 할인됩니다.
- 토큰은 글자 조각입니다. 한국어는 대략 1~1.5글자가 1토큰입니다.

### 이 사이트에서 드는 돈 (추정)

AI 브리핑 1번은 이렇게 계산했습니다.
- 헤드라인 200개, 약 3만 자를 보냅니다. 입력 약 2~3만 토큰입니다.
- 답과 생각하는 양을 합쳐 출력이 약 3천~6천 토큰입니다.

| 모델 | 1번 | 하루 3번 × 30일 |
|---|---|---|
| Opus 5.5 (지금 설정) | 약 $0.14~0.24 (200~350원) | 약 $13~22 (2~3만 원) |
| Sonnet 5.5 | 약 $0.07~0.12 (100~180원) | 약 $6~11 (1~1.6만 원) |
| Haiku 5.5 | 약 $0.005 (10원 안팎) | 약 $0.5 (1천 원 안팎) |

- 1달러를 1,450원으로 잡은 대략값입니다.
- 실제 사용량은 GitHub Actions 기록에 `입력 … 토큰, 출력 … 토큰`으로 남습니다.
- 횟수는 `build_site.py`의 `BRIEF_HOURS`, 모델은 `ai.py`의 `MODEL`에서 바꿉니다.

## 5. 약관별 주의사항

### Anthropic (Claude API)

- AI가 만든 결과물의 권리는 사용자에게 있고, API로 보낸 내용은 모델 학습에 쓰지 않습니다(상업 약관).
- 이용자에게 **AI가 말한 사실을 확인 없이 믿지 말라고 알려야** 합니다(상업 약관 D.3). 그래서 화면에 "AI 요약은 틀릴 수 있어요" 안내를 넣었습니다.
- 계정에서 일어난 모든 사용은 계정 주인 책임입니다(D.5). 그래서 키 관리가 중요합니다.
- 이용 정책(AUP)에 따라 AI가 만든 글임을 숨기지 않고, 언론사인 척하지 않습니다.

### OpenAI

- 계정 정보는 공유할 수 없습니다.
- API 키를 화면 코드에 넣어 배포하면 안 됩니다.
- ChatGPT 구독과 API 결제는 별개입니다.

### 네이버 검색 API (API HUB, 2026. 6. 25. 시행 약관)

| 조항 | 내용 | 이 프로젝트에서 한 일 |
|---|---|---|
| 7.2② | 키를 노출하면 안 됨 | 키는 내 컴퓨터에만 저장 |
| 7.3③ | 허용 범위를 넘는 저장·캐시 금지 | 검색 결과를 저장하지 않음 |
| 7.3④·⑥ | 광고 붙이기, 남에게 다시 제공하기 금지 | 공개 사이트에는 넣지 않음 |
| 7.3⑦ | 네이버와 제휴한 것처럼 보이면 안 됨 | 상표 표기 문구만 붙임 |
| 7.3⑫ | 과부하, 주기적인 자동 호출 금지 | 탭을 열 때만 검색 |
| 특약 2.1 | 결과는 따로, 고치지 않고 보여 줘야 함 | 별도 탭에 받은 그대로 표시 |

- 사용량 한도는 하루 25,000회입니다(문서 기준). 지금은 '한시적 무료'입니다.
- 그래서 **네이버 검색은 내 컴퓨터 앱에서만** 쓰고, 공개 사이트에는 분류마다 네이버 뉴스 **링크**만 둡니다.

### 구글 뉴스

- news.google.com의 robots.txt는 자동 수집을 거의 다 막고 있습니다.
- 구글 약관은 robots.txt를 어기는 자동 접근을 금지합니다.
- 그래서 **구글 뉴스는 자동으로 긁지 않고**, 사용자가 누르는 링크로만 둡니다.

### GitHub (사이트 호스팅·자동 수집)

- **Actions 용도 제한**: GitHub가 제공하는 실행기(runner)는 그 저장소 프로젝트를 만들고, 시험하고, 배포·게시하는 데만 써야 합니다. 서버에 지나친 부담을 주는 것도 금지입니다.
  - 이 저장소는 자기 사이트를 만들어 올리는 데만 Actions를 씁니다. 1시간에 한두 번, 30초 정도 걸립니다.
- **Pages와 플랜**
  - 무료 플랜은 공개 저장소에서만 Pages를 쓸 수 있습니다. 비공개 저장소에서 쓰려면 Pro가 필요합니다.
  - **Pages 사이트는 저장소가 비공개여도 주소를 아는 누구나 볼 수 있습니다.**
- **예약 실행 꺼짐**: 공개 저장소는 60일 동안 활동이 없으면 예약 실행이 꺼집니다. 워크플로가 하루 한 번 스스로 다시 켜도록 해 두었습니다.
- Pages에는 용량과 트래픽 권장 한도가 있습니다. 이 사이트는 한 번에 몇 MB라 여유가 큽니다.

## 6. 뉴스 링크와 저작권

**대법원 2021. 9. 9. 선고 2017도19025 전원합의체 판결**
- **링크를 거는 것 자체는** 저작물을 '전송'하는 것이 아니어서 저작권 침해가 아닙니다.
- 다만 **불법 복제물인 줄 알면서** 영리 목적으로 계속 링크를 걸어 퍼뜨리면, 침해를 돕는 '방조'가 될 수 있습니다.

이 사이트가 지키는 것:
- 링크는 **언론사가 직접 올린 원문**으로만 겁니다. 불법 복제 사이트로는 걸지 않습니다.
- 본문은 옮기지 않습니다. 언론사가 RSS로 직접 내보낸 **제목과 첫 문장**만 씁니다.
- robots.txt가 막은 사이트(아시아경제, MBC, 구글 뉴스)는 자동 수집하지 않습니다.
- 언론사로 넘어갈 때 이 사이트 주소를 넘기지 않습니다(`no-referrer`).

**광고나 유료화를 할 때 (주의)**
- 광고를 붙이거나 유료로 바꾸면 '영리 목적'이 되어 판단이 엄격해집니다.
- 네이버 API 결과에는 광고를 붙이면 안 됩니다(7.3④).
- 언론사 RSS도 저마다 이용 조건이 있을 수 있습니다. 상업적으로 쓰기 전에는 각 언론사 조건을 확인하거나 허락을 받는 것이 안전합니다.
- 지금처럼 개인이 보는 용도로, 광고 없이 링크만 모아 두는 방식이 가장 안전합니다.

## 7. 개인정보

- 이 사이트는 방문자 정보를 모으지 않습니다. 로그인, 쿠키, 방문 통계가 없습니다.
- 화면 설정(분류 순서, 읽은 기사 표시 등)은 **각자의 브라우저**에만 저장됩니다.
- GitHub Pages 자체는 접속 기록(IP 등)을 보안 목적으로 남길 수 있습니다(GitHub 개인정보 처리방침).

## 8. 확인하지 못한 것

- 연합뉴스 등 언론사별 RSS 이용 조건 원문
- 기사 제목만 가져다 쓰는 것에 대한 국내 판례
  - 일반적으로 짧은 제목은 저작물로 인정되기 어렵다는 견해가 많지만, 이 문서에서 직접 확인하지는 않았습니다.
- GitHub Pro의 현재 가격 (github.com/pricing에서 확인)
- 원·달러 환율 (비용표는 1달러 = 1,450원 가정)

## 출처

**Anthropic**
- [소비자 약관](https://www.anthropic.com/legal/consumer-terms)
- [상업 약관](https://www.anthropic.com/legal/commercial-terms)
- [이용 정책(AUP)](https://www.anthropic.com/legal/aup)
- [Claude Code 법률·준수 (구독 자격 사용 제한)](https://code.claude.com/docs/en/legal-and-compliance)
- 관련 보도: [The Register 2026. 2. 20.](https://www.theregister.com/2026/02/20/anthropic_clarifies_ban_third_party_claude_access), [WinBuzzer 2026. 2. 19.](https://winbuzzer.com/2026/02/19/anthropic-bans-claude-subscription-oauth-in-third-party-apps-xcxwbn/)
- [가격](https://platform.claude.com/docs/en/about-claude/pricing)
- [API 키 받기](https://platform.claude.com/docs/en/get-api-key)
- [콘솔 키 관리](https://console.anthropic.com/settings/keys)

**OpenAI**
- [이용약관](https://openai.com/policies/terms-of-use/)
- [API 가격](https://developers.openai.com/api/docs/pricing)
- [ChatGPT Plus와 API 결제](https://help.openai.com/en/articles/9039756-chatgpt-plus-vs-api-billing)
- [API 키 안전 수칙](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety)

**네이버**
- [API HUB 뉴스 검색 문서](https://api.ncloud-docs.com/docs/naver-api-hub-search-news)
- [API HUB 개요](https://guide.ncloud-docs.com/docs/apihub-overview)
- [브랜드 가이드](https://guide.ncloud-docs.com/docs/apihub-brandguide)
- [상품 소개](https://www.ncloud.com/product/applicationService/apiHub)

**Google**
- [서비스 약관](https://policies.google.com/terms)
- [Feedfetcher](https://developers.google.com/crawling/docs/crawlers-fetchers/feedfetcher)

**GitHub**
- [추가 제품 약관 (Actions)](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)
- [플랜](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)
- [Pages 소개](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages)
- [Pages 한도](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
- [사용자 도메인](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages)
- [Actions 요금](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions)
- [예약 실행](https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#schedule)

**판례 (2017도19025)**
- [국가법령정보센터 판례 원문](https://www.law.go.kr/LSW/precInfoR.do?precSeq=234953)
- [법률신문 해설](https://www.lawtimes.co.kr/news/articleView.html?idxno=175925)
- [한국저작권위원회 판례 정보](https://www.copyright.or.kr/information-materials/trend/precedents/view.do?brdctsno=49508)
