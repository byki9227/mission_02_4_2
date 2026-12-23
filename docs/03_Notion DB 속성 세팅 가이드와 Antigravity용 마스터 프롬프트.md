# 뉴스 요약 자동화 워크플로우 실행 가이드 (평가자 사전 체험용)

이 문서는 **[세미나 B] 뉴스 요약 자동화 워크플로우 만들기** 과제를 **Antigravity + Python + Gemini API + Notion API + GitHub Actions** 조합으로 직접 구축·검증하기 위한 실행 가이드입니다.

---

## 1. 사전 준비 및 확정 스펙

| 항목 | 설정 내용 |
| :--- | :--- |
| **RSS 소스** | 1) GeekNews: `https://feeds.feedburner.com/geeknews-feed`<br>2) TechCrunch AI: `https://techcrunch.com/category/artificial-intelligence/feed` |
| **주제 필터링 키워드** | `AI`, `인공지능`, `LLM`, `생성형`, `에이전트`, `OpenAI`, `Gemini`, `Claude`, `Anthropic`, `GPT`, `RAG`, `모델` (OR 조건, 대소문자 무시, 영문 약어는 단어 경계 `\b` 적용) |
| **텍스트 요약 + 감성 분석** | `gemini-3.5-flash-lite` (기사 1건당 **1회 호출**로 3줄 요약 + 감성 태그 JSON 동시 생성) |
| **썸네일 생성 (보너스 1)** | `gemini-3.1-flash-lite-image` (유료 티어, 기사 주제 기반 1K 썸네일 1장 생성) |
| **자동 실행 스케줄** | 매일 오전 09:00 KST (`cron: '0 0 * * *'` UTC, GitHub Actions) |
| **안정성 / 비용 정책** | 중복 방지 키(`GUID` 또는 원문 URL SHA-256 해시) 적용, 오류 시 **최대 2회 재시도** 후 로그 기록 및 안전 종료 |

---

## 2. Notion DB 속성 세팅 가이드

### 2-1. 데이터베이스 생성 및 속성(Property) 구성
Notion 무료 플랜에서 새 페이지를 만들고 **데이터베이스 - 전체 페이지(Database - Full page)**를 생성한 뒤, 아래 7개 속성을 정확히 같은 이름과 타입으로 추가합니다.

| 속성명 (권장) | Notion 속성 타입 | 용도 및 비고 |
| :--- | :--- | :--- |
| `제목` | **제목 (Title)** | 기본 생성되는 이름 속성을 `제목`으로 변경 |
| `요약문` | **텍스트 (Text)** | AI가 생성한 3줄 이내 요약문 저장 |
| `원문 링크` | **URL** | RSS 기사의 원문 링크 저장 |
| `발행일시` | **날짜 (Date)** | RSS 기사의 발행 일시(ISO 8601) 저장 |
| `중복방지키` | **텍스트 (Text)** | 동일 기사 중복 저장 방지용 키 (`GUID` 또는 URL SHA-256 해시) |
| `감성태그` | **선택 (Select)** | 보너스 2용 — 옵션으로 `긍정`, `부정`, `중립` 3개 미리 추가 |
| `썸네일` | **파일과 미디어 (Files & media)** | 보너스 1용 — 생성된 썸네일 이미지 첨부 (또는 외부 URL 연결) |

### 2-2. Notion API 연결 및 ID 확보
1. [Notion Developers](https://www.notion.so/my-integrations) 접속 → **새 연결(New integration / Internal connection)** 생성.
2. 이름(예: `DailyNewsBot`) 입력 후 워크스페이스 선택 → 권한에서 **콘텐츠 읽기/업데이트/삽입(Read, Update, Insert content)** 활성화.
3. 발급된 **Internal Integration Secret (`ntn_...` 또는 `secret_...`)**을 복사해 안전하게 보관합니다.
4. 생성한 Notion 데이터베이스 페이지 우측 상단 `•••` 메뉴 → **연결(Connections)** → 방금 만든 `DailyNewsBot`을 추가합니다.
5. 데이터베이스 페이지 URL에서 **Database ID**를 확인합니다.
   * 예: `https://www.notion.so/workspace-name/a1b2c3d4e5f6...7890?v=...` 에서 `?v=` 앞의 **32자리 문자열**이 `NOTION_DATABASE_ID`입니다.
6. 과제 제출용 **보기 권한 링크** 확보: DB 페이지 우측 상단 `공유(Share)` → `게시(Publish)` 탭에서 웹에 게시(읽기 전용) 후 공개 URL을 복사해 둡니다.

> **참고 (Notion 무료 플랜 썸네일 업로드 팁):**  
> Notion 무료 플랜은 파일 업로드 시 파일당 5 MiB, 워크스페이스 누적 512MB 제한이 있습니다. 생성된 이미지를 Notion File Upload API로 직접 올리거나, 테스트 용량을 아끼려면 저장소 내/외부 URL로 호스팅해 `external` 타입으로 연결할 수 있습니다. 아래 마스터 프롬프트는 **Notion File Upload API 직접 업로드(실패 시 본문/로그 기록 후 텍스트 저장은 정상 완료)** 방식으로 안전하게 설계되어 있습니다.

---

## 3. Antigravity용 마스터 프롬프트

Antigravity에서 새 프로젝트 폴더(예: `news-summary-automation`)를 연 뒤, 아래 프롬프트를 그대로 복사하여 입력하고 실행하세요.

```text
너는 시니어 파이썬 백엔드 및 자동화 엔지니어야.
현재 작업 폴더에 [뉴스 요약 자동화 워크플로우] 프로젝트를 처음부터 끝까지 구현하고, 로컬 테스트와 GitHub Actions 배포 파일, 제출용 문서 템플릿까지 모두 생성해 줘.

[1. 기술 스택 및 제약 사항]
- 언어: Python 3.11+
- 주요 라이브러리: feedparser, google-genai, requests (또는 notion-client), python-dotenv, pytest
- 금지 사항: RSS 피드에 없는 웹 페이지를 강제로 크롤링(스크래핑)하지 말 것. 반드시 RSS XML에 포함된 title, link, summary/description, published 정보만 사용할 것.
- 보안: 모든 API 키와 ID는 `.env` 및 환경 변수로만 관리하고 `.gitignore`에 `.env`, `__pycache__/`, `*.png`(임시 생성 이미지) 등을 등록할 것. 로그에 API 키가 절대 출력되지 않도록 마스킹할 것.

[2. 핵심 비즈니스 로직 및 요구사항]
1) 데이터 수집 (`src/rss_fetcher.py`)
   - 대상 RSS:
     * https://feeds.feedburner.com/geeknews-feed
     * https://techcrunch.com/category/artificial-intelligence/feed
   - 키워드 필터링(OR 조건, 대소문자 무시):
     * 한글 키워드: 인공지능, 생성형, 에이전트, 모델
     * 영문 키워드(단어 경계 정규식 `\b` 적용): AI, LLM, OpenAI, Gemini, Claude, Anthropic, GPT, RAG
   - 두 피드에서 최신순으로 정렬하여 조건을 만족하는 기사 목록을 반환한다.
   - 중복 방지 키(`dedup_key`)는 RSS의 `id`/`guid`가 있으면 이를 SHA-256 해시하고, 없으면 `link`를 SHA-256 해시해 생성한다.

2) 중복 검사 (`src/notion_service.py`)
   - Notion API를 사용해 `중복방지키` 속성에 동일한 `dedup_key`가 이미 존재하는지 조회한다.
   - 최신 기사부터 순회하며 **아직 저장되지 않은 조건 일치 기사 1건**을 선택한다.
   - 모든 후보 기사가 이미 저장되었거나 조건 일치 기사가 0건이면, 에러를 내지 않고 정상 스킵 로그를 남긴 뒤 종료(exit code 0)한다.

3) AI 요약 및 감성 분석 (`src/ai_service.py`)
   - 모델: `gemini-3.5-flash-lite` (google-genai SDK 사용)
   - 원칙: **기사 1건당 API 호출 1회**로 Structured Output(JSON)을 받아 아래 두 값을 동시에 생성한다.
     * `summary`: 한국어 3줄 이내 불릿 요약 (각 줄은 `- `로 시작, 전체 3줄 엄수)
     * `sentiment`: `긍정`, `부정`, `중립` 중 하나
     * `image_prompt`: 썸네일 생성을 위한 영문 이미지 프롬프트 1문장 (텍스트 없는 깔끔한 테크 일러스트 스타일)

4) 썸네일 이미지 생성 — 보너스 1 (`src/ai_service.py`)
   - 모델: `gemini-3.1-flash-lite-image`
   - `image_prompt`를 사용해 1K 해상도 썸네일 이미지(PNG)를 1장 생성한다.
   - 썸네일 생성 또는 업로드가 실패하더라도, 핵심 기능(뉴스 요약 텍스트 저장)은 중단되지 않도록 예외를 분리 처리하고 경고 로그만 남긴다.

5) Notion DB 저장 (`src/notion_service.py`)
   - Notion API 최신 버전 호환성을 고려하여 구현하되, `NOTION_DATABASE_ID`를 기준으로 아래 7개 속성에 정확히 매핑 저장한다:
     * `제목` (Title)
     * `요약문` (Rich Text)
     * `원문 링크` (URL)
     * `발행일시` (Date, ISO 8601 형식 변환)
     * `중복방지키` (Rich Text)
     * `감성태그` (Select: 긍정/부정/중립)
     * `썸네일` (Files & media: Notion File Upload API를 통해 PNG 업로드 후 첨부)

6) 안정성 및 에러 처리 (`src/utils.py`, `src/main.py`)
   - 외부 API(RSS, Gemini, Notion) 호출 시 일시적 오류에 대비해 **최대 2회 재시도(총 최대 3회 시도)**하는 재시도 데코레이터/헬퍼를 구현한다(지수 백오프 적용).
   - 재시도 상한(2회) 초과 시 상세 원인을 로그로 남기고 무한 루프 없이 안전하게 종료한다.
   - 실행 결과(성공/스킵/실패)를 한눈에 볼 수 있는 구조화된 로그를 출력한다.

[3. 테스트 코드 작성 (`tests/test_workflow.py`)]
- `pytest`로 아래 4가지 시나리오를 검증하는 단위 테스트를 작성해 줘:
  1. 영문 단어 경계 정규식 테스트 (`AI`는 매칭되고 `email`, `paid`는 매칭되지 않아야 함)
  2. 중복 방지 키 생성 및 이미 저장된 기사 스킵 동작 테스트 (Mock 활용)
  3. API 오류 발생 시 재시도가 정확히 최대 2회까지만 수행되고 종료되는지 테스트
  4. 3줄 요약 포맷 및 감성 태그(`긍정`/`부정`/`중립`) 파싱 검증 테스트

[4. GitHub Actions 워크플로우 (`.github/workflows/daily_news.yml`)]
- 매일 한국 시간 오전 09:00 (`cron: '0 0 * * *'`) 자동 실행 + `workflow_dispatch` 수동 실행 지원.
- Secrets: `GEMINI_API_KEY`, `NOTION_API_KEY`, `NOTION_DATABASE_ID` 사용.
- 실행 실패 시 GitHub Actions 로그에서 원인을 바로 파악할 수 있게 구성.

[5. 제출용 문서 템플릿 생성]
- `.env.example`: 필요한 환경 변수 키 목록 (실제 값 비움)
- `README.md`: 과제 제출 규격에 맞춘 템플릿 (프로젝트 개요, 사용 도구 명시, 주제 필터링 기준 및 선택 이유, 에러 처리 정책 및 선택 이유, 보너스 기능 설명, Notion 보기 권한 링크 자리, 스크린샷 첨부 자리 포함)
- `워크플로우설명.md`: [1] 스케줄 트리거 → [2] RSS 수집 → [3] 키워드 필터링 및 중복 검사 → [4] Gemini 요약/감성분석/썸네일 생성 → [5] Notion DB 저장 → [6] 예외 처리 흐름을 Mermaid 다이어그램과 단계별 표로 설명

[6. 진행 방식]
- 먼저 폴더 구조와 전체 파일을 생성하고, `requirements.txt`를 설치해 줘.
- 그다음 `pytest`를 실행해서 모든 단위 테스트가 통과하는지 확인하고 결과를 보고해 줘.
```

---

## 4. Antigravity 실행 후 단계별 검증 체크리스트

Antigravity가 코드 생성과 `pytest` 통과를 완료하면, 아래 순서대로 직접 실행하며 평가자 관점의 검증을 진행합니다.

### 1단계: `.env` 파일 설정
프로젝트 루트에 `.env` 파일을 만들고 발급받은 키를 입력합니다.
```env
GEMINI_API_KEY=여기에_제미나이_API_키_입력
NOTION_API_KEY=여기에_노션_시크릿_토큰_입력
NOTION_DATABASE_ID=여기에_노션_DB_ID_32자리_입력
```

### 2단계: 로컬 실행 및 3대 핵심 시나리오 테스트
1. **정상 동작 확인**: `python -m src.main` 실행 → Notion DB에 기사 1건(`제목`, `요약문`, `원문 링크`, `발행일시`, `중복방지키`, `감성태그`, `썸네일`)이 모두 올바른 속성에 들어갔는지 확인합니다.
2. **중복 방지 확인**: 직후에 `python -m src.main`을 한 번 더 실행 → 방금 저장된 기사는 스킵되고, 그다음 최신 기사가 저장되거나 후보가 없으면 정상 스킵되는지 확인합니다.
3. **에러/재시도 상한 확인**: `GEMINI_API_KEY`를 임시로 잘못된 값으로 바꾼 뒤 실행 → 정확히 **최대 2회 재시도** 후 무한 루프 없이 로그를 남기고 종료되는지 확인합니다. (테스트 후 원래 키로 복구)

### 3단계: GitHub 저장소 배포 및 자동 실행 검증
1. GitHub에 새 저장소를 만들고 프로젝트를 푸시합니다. (`.env`가 올라가지 않았는지 반드시 확인)
2. GitHub 저장소 `Settings` → `Secrets and variables` → `Actions` → `New repository secret`에서 아래 3개를 등록합니다.
   * `GEMINI_API_KEY`
   * `NOTION_API_KEY`
   * `NOTION_DATABASE_ID`
3. `Actions` 탭 → `Daily News Summary` 워크플로우 선택 → `Run workflow` 버튼으로 수동 실행 테스트를 완료합니다.

### 4단계: 최종 산출물 패키징 및 보안 점검
* `워크플로우구조.png` (Mermaid 다이어그램 또는 GitHub Actions 성공 화면 캡처) 저장
* `노션DB저장결과.png` (실제 저장된 Notion DB 화면 캡처) 저장
* `README.md`에 Notion 공개 보기 링크와 스크린샷 연결
* **보안 최종 점검**: 코드, 문서, 스크린샷 어디에도 API 키, 토큰, 개인 이메일이 노출되지 않았는지 확인