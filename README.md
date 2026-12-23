# 📰 AI 뉴스 요약 자동화 워크플로우

매일 오전 9시(KST), 기술 뉴스 RSS에서 **AI 주제 기사 1건**을 골라 **Gemini로 3줄 요약 + 감성 태그 + 썸네일**을 만들고 **Notion DB**에 자동 저장하는 파이프라인입니다.

- 🔗 **Notion 공개 DB 보기:** [뉴스 요약 자동화 워크플로우 DB](https://painted-operation-83a.notion.site/43e513d1bfbb800084cff2d8a21013b2?v=6ed513d1bfbb8261846b088d1f626654&source=copy_link) — 로그인 없이 열리는 공개 게시 링크입니다.
- 🌐 **배포 웹 앱:** [AI Daily Brief](https://dailynews-brief.vercel.app/)
- ⚙️ **GitHub Actions 실행 기록:** [워크플로우 실행 내역](https://github.com/byki9227/mission_02_4_2/actions)
- 📄 워크플로우 단계별 설명: [워크플로우설명.md](./워크플로우설명.md)
- 📦 평가용 워크플로우 명세(JSON): [워크플로우내보내기.json](./워크플로우내보내기.json) — Vercel 네이티브 내보내기가 아닌 코드·설정 기반 설명용 스냅샷

| 워크플로우 구조 | Notion DB 저장 결과 |
|---|---|
| ![워크플로우 구조](./워크플로우구조.png) | ![Notion 저장 결과](./노션DB저장결과.png) |

> Notion 공개 링크는 로그인하지 않은 상태로 열리는 것과 실제 기사 목록을 확인했습니다. 캡처에는 제목·요약·원문 링크·발행일시·중복방지키·감성태그가 보입니다. 썸네일 속성은 화면에 표시되지 않으므로 썸네일까지 증명하려면 해당 열을 보이게 한 추가 캡처를 첨부하세요.

---

## 1. 사용 도구

| 구분 | 도구 |
|---|---|
| 자동화 / 스케줄러 | **GitHub Actions** (cron `0 0 * * *` = 매일 09:00 KST, 수동 실행 지원) |
| 개발 환경 | **Antigravity** (AI 코딩 에이전트), Python 3.11+ |
| 데이터 수집 | RSS (`feedparser`) — GeekNews, TechCrunch AI |
| 요약 + 감성 분석 | **Google Gemini API** 6개 모델 순차 폴백 (`gemini-3.5-flash-lite` 기본 → `gemini-3.1-flash-lite` → `gemini-3.6-flash` → `gemini-3.5-flash` → `gemini-3.7-flash` → `gemini-4-hydrogen`, Structured Output JSON) |
| 썸네일 생성 | **Google Gemini API** `gemini-3.1-flash-lite-image` (1K, 16:9) |
| 저장 도구 | **Notion** (Notion API + File Upload API) |
| 테스트 | `pytest` (47개 단위 테스트 통과). Next.js 앱은 Vercel 배포본으로 확인했으며, 로컬 프로덕션 빌드는 별도 실행하지 않았습니다. |
| 퍼블릭 웹 로비 (`/web`) | **Next.js (App Router, TypeScript, Tailwind CSS)** + **Cloud Firestore** (로그인 없는 공개 읽기 전용) |

## 2. 작업 과정 요약

1. Notion DB 7개 속성 설계(제목/요약문/원문 링크/발행일시/중복방지키/감성태그/썸네일) 및 Integration 연결
2. RSS 수집 모듈 작성 — RSS XML의 title·link·summary·published만 사용(크롤링 없음)
3. 키워드 필터(한글 부분일치 + 영문 단어 경계 정규식) 및 SHA-256 중복 방지 키 구현
4. Gemini 1회 호출로 요약·감성·이미지 프롬프트를 JSON으로 동시 생성
5. 썸네일 생성 → Notion File Upload API로 업로드 → 페이지 속성에 첨부
6. 최대 2회 재시도(지수 백오프) + 단계별 결과 로그(SUCCESS / SKIPPED / FAILED)
7. pytest 단위 테스트 작성 → GitHub Actions 스케줄 배포

## 3. 주제 필터링 기준과 선택 이유

| 구분 | 키워드 | 매칭 방식 |
|---|---|---|
| 한글 | 인공지능, 생성형, 에이전트, 모델 | 부분 일치 |
| 영문 | AI, LLM, OpenAI, Gemini, Claude, Anthropic, GPT, RAG | 단어 경계 `\b` + 대소문자 무시 (`re.ASCII`) |

- 검사 대상: RSS의 **제목 + 요약(description)**, 조건은 **OR**
- **선택 이유**
  - 미션 주제가 "AI 기술 뉴스"이므로 기업명(OpenAI/Anthropic), 모델명(GPT/Gemini/Claude), 기술 용어(LLM/RAG)까지 포함해 누락을 줄였습니다.
  - 영문 약어에 단어 경계를 적용해 `email`, `paid`, `said` 같은 오탐을 막았습니다.
  - `re.ASCII`를 사용해 한글을 단어 문자로 보지 않게 했습니다. 그래서 `AI가`, `LLM을`처럼 조사가 붙은 한국어 기사도 정상 매칭됩니다.
  - 필터를 **요약 앞 단계**에 두어 불필요한 Gemini 호출(비용)을 줄였습니다.

## 4. 에러 처리 정책과 선택 이유

| 상황 | 처리 | 종료 코드 |
|---|---|---|
| RSS·Notion·썸네일 일시 오류 (네트워크, 429, 5xx) | **최대 2회 재시도** (1초 → 2초 지수 백오프, 총 3회 시도) | — |
| Gemini 요약 모델 오류 (503/504/429/타임아웃 등) | 대기 없이 **다음 우선순위 모델로 즉시 순차 전환** (총 6개 모델) | — |
| 재시도 상한 초과 | 원인 로그 기록 후 **안전 종료**, Actions 실패 표시(❌)로 알림 | 1 |
| Notion 4xx (속성명 오류, 권한 없음) | 재시도해도 결과가 같아 **즉시 중단** | 1 |
| 피드 1개 실패 | 해당 피드만 건너뛰고 나머지 피드로 계속 진행 | — |
| 조건 일치 기사 0건 / 모두 저장됨 | 정상 **스킵** 로그 | 0 |
| 썸네일 생성·업로드 실패 | 경고 로그만 남기고 **텍스트 저장은 계속** 진행 | 0 |
| 요약이 3줄 초과 / 감성 값 이상 | 3줄로 자르고, 감성 값은 `중립`으로 보정 | — |

- **선택 이유**
  - 재시도 2회면 일시적인 네트워크 오류는 대부분 회복됩니다. 상한을 두어 무한 루프와 API 비용 폭증을 막습니다(미션 규칙 준수).
  - 1일 1회 스케줄이므로 실패하면 다음 날 자동으로 다시 시도됩니다. 실패 상태는 GitHub Actions의 실패 표시와 이메일 알림으로 확인할 수 있습니다.
  - 보너스 기능(썸네일)이 실패하더라도 핵심 기능(요약 저장)은 실행되도록 단계를 분리했습니다.
  - 기타 안전장치: `timeout-minutes: 10`, `concurrency`로 중복 실행 방지, 로그에 API 키 마스킹.

## 5. 비용 · 중복 방지

- **중복 방지 키:** RSS `guid`(없으면 `link`)의 SHA-256 해시를 `중복방지키` 속성(Notion) 및 문서 ID(Firestore `articles/{dedup_key}`)로 사용합니다.
- **요약 호출:** 기사 1건당 1회(재시도 제외). 요약·감성·이미지 프롬프트를 한 번의 호출로 함께 받습니다.
- **Firebase 무료 플랜(Spark) 자동 용량 보호:**
  - **180일 보관 주기 (`RETENTION_DAYS=180`)**: 저장 시각(`created_at`) 기준 180일이 지난 기사와 연결된 썸네일은 오래된 순으로 자동 삭제됩니다. (각 문서에 `expires_at` 필드도 함께 기록)
  - **80% 용량 상한 (`FIRESTORE_FREE_LIMIT_MB=1024`, `FIRESTORE_CLEANUP_THRESHOLD_PCT=80`)**: 추정 저장 용량이 무료 플랜 한도(1 GiB)의 80%를 넘으면 저장 시각이 가장 오래된 기사부터 순차 삭제해 80% 미만으로 자동 유지합니다.

## 6. 보너스 기능

- **보너스 1 · 썸네일:** RSS 내장 이미지를 우선 사용합니다. 없으면 설정에 따라 Gemini/무료 AI 이미지 생성을 시도하고, 절차적 테크 일러스트를 폴백으로 만듭니다. Gemini 이미지 생성은 기본 비활성화이며, 썸네일이 준비되면 Notion File Upload API와 Firebase 저장 경로에 전달합니다.
- **보너스 2 · 감성 분석 태그:** 요약 호출에서 `긍정/부정/중립` 중 하나를 받아 `감성태그`(Select)에 저장합니다. Structured Output의 enum으로 값을 제한합니다.

## 7. 실행 방법

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env.local      # 값 입력 (.env.local > .env 순으로 읽음)
pytest                            # 단위 테스트
python -m src.main                # 1회 실행
```

GitHub Actions: `Settings → Secrets and variables → Actions`에 `GEMINI_API_KEY`, `NOTION_API_KEY`, `NOTION_DATABASE_ID`, `FIREBASE_SERVICE_ACCOUNT_JSON` (선택: `FIREBASE_STORAGE_BUCKET`) 등록 → `Actions → Daily News Summary → Run workflow`

## 8. Firebase 백엔드 및 퍼블릭 웹 로비 (`/web`) 실행 · 배포

### 8-1. 로컬 MVP 웹 앱 실행 (`http://localhost:3000`)
```bash
cd web
copy .env.local.example .env.local   # NEXT_PUBLIC_FIREBASE_* 값 입력
npm install
npm run dev
```

### 8-2. Firebase Console & Firestore 규칙/인덱스 배포
1. Firebase 콘솔 → **Firestore Database** 생성 (프로덕션 모드).
2. 프로젝트 루트에서 보안 규칙과 복합 인덱스 배포:
   ```bash
   npx -y firebase-tools@latest deploy --only firestore:rules,firestore:indexes --project <PROJECT_ID>
   ```
   - `firestore.rules`: `articles/{dedupKey}` 공개 읽기 전용(`allow read: if true; allow write: if false;`), 그 외 모든 경로 차단.
   - 쓰기는 GitHub Actions에서 **Firebase Admin SDK**(`FIREBASE_SERVICE_ACCOUNT_JSON`)로만 수행합니다.

### 8-3. 배포 (Vercel / Firebase Hosting)
- **Vercel**: Root Directory를 `web`으로 지정하고 `NEXT_PUBLIC_FIREBASE_*` 환경 변수 7개 등록 후 배포. 배포 앱: [dailynews-brief.vercel.app](https://dailynews-brief.vercel.app/)
- **Firebase Hosting**: `web`에서 `npm run build` 후 Firebase App Hosting 또는 Hosting으로 배포.

## 9. 폴더 구조

```
.
├── .github/workflows/daily_news.yml   # 스케줄 트리거 (Notion + Firestore 듀얼 라이트)
├── firestore.rules · firestore.indexes.json · firebase.json
├── src/
│   ├── main.py                # 전체 흐름 제어 + 듀얼 라이트
│   ├── rss_fetcher.py         # RSS 수집, 키워드 필터, 중복 키
│   ├── ai_service.py          # Gemini 6개 모델 순차 폴백 + 썸네일
│   ├── notion_service.py      # Notion 중복 조회, 파일 업로드, 페이지 저장
│   ├── firebase_service.py    # Firestore Admin 쓰기 + WebP 썸네일 압축/저장
│   └── utils.py               # 재시도 데코레이터, 로그 마스킹
├── web/                       # Next.js 퍼블릭 뉴스 브리핑 로비 (로그인 없음)
├── tests/test_workflow.py
├── README.md · 워크플로우설명.md · 워크플로우구조.png · 노션DB저장결과.png
└── 코랩세션리포트.md
```

> 🔒 API 키는 `.env.local`(로컬)과 GitHub Secrets에만 저장하며, `.env`·`.env.local`은 `.gitignore`로 커밋에서 제외합니다.
