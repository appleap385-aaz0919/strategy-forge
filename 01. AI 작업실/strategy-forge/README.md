# StrategyForge

> 신사업 전략 검토 멀티 에이전트 시스템
> 사용자가 사업 아이디어를 제출하면 10개 AI 에이전트가 협업하여 **요구사항 분석 → 시장성 조사 → 사업성 검토 → 전략 토론 → 최종 보고서**를 자동으로 생성합니다.

본 리포지토리는 [Spec-Driven Development (spec-kit)](https://github.com/github/spec-kit) 프로세스를 따릅니다.

---

## 📊 현재 상태: **Phase 8 (품질 개선)**

| Phase | 내용 | 상태 |
|-------|------|------|
| 0 | 스캐폴딩 (no Docker) | ✅ |
| 1 | 에이전트 런타임 (BaseAgent, LLM, Mock) | ✅ |
| 2 | Team 1 E2E (아이디어 인테이크) | ✅ |
| 3 | Team 2 + SSE + 검증 루프 | ✅ |
| 4 | Team 3 + XLSX 재무 모델 | ✅ |
| 5 | Team 4 5라운드 토론 + 조기 종료 | ✅ |
| 6 | Team 5 최종 보고서 + DOCX/PDF | ✅ |
| 7 | 에러 핸들링 + 비용 대시보드 + 복구 | ✅ |
| 8 | 품질 개선 + 문서화 | 🟡 진행 중 |

**테스트**: 56/56 통과 · **커버리지**: 87% · **TypeScript**: 오류 0

---

## 🎯 주요 기능

- **10개 AI 전문가 에이전트**: Team 1(요구사항) · Team 2(시장) · Team 2-2(검증) · Team 3(사업성) · Team 3-2(검증) · Team 4-1/4-2/4-3(전략 3팀) · Team 4-4(스코어러/최종검증) · Team 5(보고서)
- **검증 루프**: Team 2/3/4 각 90점 기준, 3회 반려 한도
- **5라운드 전략 토론**: 조기 종료(90점) + 최고점 강제 선정
- **실시간 진행 표시**: SSE + Last-Event-ID 재연결
- **다운로드**: Markdown / PDF(브라우저 인쇄) / DOCX / XLSX
- **비용 상한**: 세션당 $30 하드캡
- **세션 복구**: 3회 반려 후 restart / redesign / 새 세션
- **익명 세션**: 쿠키 UUID, 로그인 불필요
- **한국어/영어** 선택 가능

---

## 🔧 요구 사항

**Docker 불필요**. 다음만 설치되어 있으면 됩니다:

- **Python 3.12+** — https://www.python.org/downloads/
- **Node.js 20+** — https://nodejs.org/
- **pnpm 9+** — `npm install -g pnpm`

DB는 SQLite 파일(`./storage/strategy_forge.db`), 파일 저장은 로컬 디스크(`./storage/artifacts`) 사용.

### 선택적 의존성
| 기능 | 설치 |
|------|------|
| **PDF 서버 생성** | `pip install -e ".[pdf]"` + [GTK3 Runtime](https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer) (Windows) |
| **실제 Claude 호출** | `.env`에 `ANTHROPIC_API_KEY` 설정 + `LLM_MOCK=false` |

> **추천**: PDF는 브라우저 **"Ctrl+P → PDF로 저장"**으로 대신 — GTK3 설치 불필요.

---

## 🚀 빠른 시작

### Windows

```powershell
# 1. 의존성 설치 (최초 1회, 5~10분)
scripts\setup.bat

# 2. API 서버 (터미널 1)
scripts\dev-api.bat

# 3. 웹 서버 (터미널 2)
scripts\dev-web.bat
```

### macOS / Linux

```bash
cp .env.example .env
make setup
make dev-api        # 터미널 1
make dev-web        # 터미널 2
```

### 접속
- 웹: http://localhost:3000
- API: http://localhost:8000
- API 문서(Swagger): http://localhost:8000/docs
- API 헬스: http://localhost:8000/health

---

## 🧭 사용 흐름

1. **대시보드** → "아이디어 제출하기 →"
2. **아이디어 입력 폼** (항목별 또는 자유 서술)
3. **Team 1 분석** → 필요 시 추가 질문에 답변 (최대 3회)
4. **"Team 2 시장 분석 시작"** 클릭 → 자동 반려-재작업 루프
5. **"Team 3 사업성 검토 시작"** 클릭 → 스코어카드 생성
6. **"Team 4 전략 토론 시작"** 클릭 → 3팀 5라운드 토론
7. **"Team 5 최종 보고서 작성 시작"** 클릭
8. **다운로드**: 📄 Markdown / 📕 PDF(인쇄) / 📘 DOCX / 📊 재무 XLSX

## 🛡 무한 루프·비용 폭주 방지 (4중 안전장치)
| 레벨 | 제한 | 동작 |
|------|------|------|
| 반려 한도 | 3회 | 4번째 반려 → `aborted` + 최고점 보존 |
| 토론 라운드 | 5 하드캡 | 90점 조기 종료 or 최고점 선정 |
| **비용 상한** | $30 | 각 에이전트 호출 전 체크, 초과 시 즉시 중단 |
| 타임아웃 | 3600초 | `.env`의 `SESSION_TIMEOUT_SEC` |

---

## 🏗 프로젝트 구조

```
strategy-forge/
├── apps/
│   ├── api/                        FastAPI 백엔드 (Python 3.12)
│   │   ├── src/strategy_forge/
│   │   │   ├── agents/             10개 에이전트 구현
│   │   │   ├── orchestrator/       상태 전이 + 파이프라인 + cost guard
│   │   │   ├── events/             인메모리 pub/sub + SSE
│   │   │   ├── reports/            XLSX·DOCX·PDF 변환기
│   │   │   ├── api/                FastAPI 라우터
│   │   │   ├── db/                 SQLAlchemy async + SQLite
│   │   │   ├── llm/                Anthropic 클라이언트 + Mock
│   │   │   ├── models/             ORM (6개 테이블)
│   │   │   ├── schemas/            Pydantic DTO
│   │   │   └── state.py            상태 머신 + ALLOWED_TRANSITIONS
│   │   ├── prompts/                에이전트 프롬프트 (frontmatter)
│   │   └── tests/                  56개 테스트 (unit + integration)
│   └── web/                        Next.js 14 프론트엔드
│       └── src/
│           ├── app/sessions/       세션 상세 페이지
│           ├── components/         Timeline · DebateViewer · ReportViewer · CostDashboard · AbortRecovery
│           ├── hooks/              useSessionEvents (SSE)
│           └── lib/                API 클라이언트
├── scripts/                        Windows 배치 스크립트
├── docs/                           아키텍처·API 문서
└── .specify/                       SDD 산출물 (constitution/spec/plan/tasks)
```

---

## 📚 문서

- **[아키텍처](docs/architecture.md)** — 컴포넌트 다이어그램 + 데이터 흐름
- **[API Reference](docs/api-reference.md)** — 전체 엔드포인트 + SSE 이벤트 타입
- **SDD 산출물** — `.specify/specs/001-strategy-forge/` 하위 spec/plan/tasks

---

## 🧪 테스트

```bash
# 전체 테스트 (56개)
cd apps/api
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # macOS/Linux
pytest

# 커버리지 포함
pytest --cov=src/strategy_forge --cov-report=term-missing

# 특정 카테고리만
pytest -m unit
pytest -m integration
```

---

## 🔄 LLM 백엔드 3종 (Mock / API / Bridge)

| 모드 | 설정 | 인증 | 특성 | 비용 |
|------|------|------|------|------|
| **Mock** (기본) | `LLM_BACKEND=mock` or `LLM_MOCK=true` | 없음 | fixture 응답 · 세션당 ~3분 | $0 |
| **API** | `LLM_BACKEND=api` + `ANTHROPIC_API_KEY` | API 키 | 실제 Claude · 운영용 | ~$10~20/세션 |
| **Bridge** ⭐ | `LLM_BACKEND=bridge` | **Claude Code OAuth** 구독 | 실제 Claude · **API 키 불필요** | 구독에 포함 |

### Bridge 모드 (Claude Code 구독으로 데모 실행)

Node.js 서비스(`apps/claude-bridge`)가 Claude Agent SDK를 OAuth로 감싸서 HTTP로 노출 → Python 백엔드가 호출. API 키 없이 실 Claude 사용 가능.

**Prerequisites**:
```powershell
npm install -g @anthropic-ai/claude-code
claude       # 최초 1회 브라우저 OAuth 완료
set ANTHROPIC_API_KEY=
```

**실행** (터미널 4 추가):
```powershell
scripts\dev-bridge.bat
```

`.env` 수정:
```
LLM_BACKEND=bridge
LLM_MOCK=false
CLAUDE_BRIDGE_URL=http://127.0.0.1:8001
```

터미널 2(API) 재시작 → 웹에서 새 세션 → 실 Claude 응답. **운영 배포 시에는 API 키(`LLM_BACKEND=api`) 권장**.

### Real 모드 전환 전 체크리스트
메모리 파일 참조: [Real 전환 체크리스트](../../../.claude/projects/D--jaehyuk-myung-claude-demo-Demo-23---------01--AI----/memory/project_real_mode_transition.md)

1. `.env`에 `ANTHROPIC_API_KEY` 설정
2. `LLM_MOCK=false`
3. `prompts/Team2_Market.md` frontmatter의 `tools: []` → `tools: [web_search]`
4. 터미널 2(API) 재시작
5. 비용 상한 `SESSION_COST_LIMIT_USD` 확인 (기본 $30)

---

## 🐛 트러블슈팅

### `'pnpm'은(는) 내부 또는 외부 명령이 아닙니다`
```powershell
npm install -g pnpm
```

### 파이썬 venv 생성 실패
```powershell
# Python 3.12 설치 확인
python --version
# 없으면 https://www.python.org/downloads/
```

### API 서버가 파일 변경을 감지 못함
터미널 2에서 `Ctrl+C` → `scripts\dev-api.bat` 재실행.
(uvicorn `--reload` 옵션이 파일 변화 시 자동 재기동하지만 가끔 놓침)

### 세션 상태가 고착됨 (team2_analysis 등에서 멈춤)
1. `GET /sessions/{id}` 로 상태 확인
2. 중단된 경우 DB 직접 수정:
   ```bash
   cd apps/api
   .venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('storage/strategy_forge.db'); c.execute(\"UPDATE sessions SET state='aborted' WHERE id='SESSION_ID'\"); c.commit()"
   ```
3. 웹에서 세션 재로드 → AbortRecovery UI에서 "재시작" 클릭

### PDF 다운로드 실패 (501)
브라우저 **Ctrl+P → "PDF로 저장"** 사용. 서버사이드 PDF는 GTK3 Runtime 설치 필요.

### 브라우저 쿠키 문제로 403
DevTools → Application → Cookies에서 `sf_anon_id` 확인. 없으면 대시보드로 돌아가 새 세션 생성.

---

## 🧭 SDD 산출물 위치

| 산출물 | 경로 |
|--------|------|
| Constitution | `.specify/memory/constitution.md` |
| Spec | `.specify/specs/001-strategy-forge/spec.md` |
| Clarify | `.specify/specs/001-strategy-forge/clarify.md` |
| Plan (+ D-01~D-09 deviations) | `.specify/specs/001-strategy-forge/plan.md` |
| Tasks | `.specify/specs/001-strategy-forge/tasks.md` |
| Sample 01 | `.specify/specs/001-strategy-forge/samples/sample_01_question_bank.md` |

---

## 📄 라이선스

TBD
