# StrategyForge — API Reference

**Base URL**: `http://localhost:8000`
**인증**: `sf_anon_id` 쿠키 (UUID). 세션 생성 시 자동 발급.
**Content-Type**: `application/json` 외 명시된 경우만 표기.
**OpenAPI Schema**: http://localhost:8000/docs

---

## 1. Health & Meta

### `GET /health`
서버·환경·모드 상태 조회.
```json
{
  "status": "ok",
  "app": "StrategyForge",
  "version": "0.1.0",
  "env": "development",
  "llm_mock": true,
  "database": "sqlite",
  "event_bus": "memory",
  "storage_backend": "local"
}
```

### `GET /`
간단한 welcome 응답.

### `POST /hello`
Phase 1 스모크 테스트용. 본문: `{"message": "...", "locale": "ko"|"en"}` → Hello Agent 실행.

---

## 2. Sessions

### `POST /sessions`
새 세션 생성.
- **Body**: `{"locale": "ko" | "en"}`
- **Set-Cookie**: `sf_anon_id` (쿠키 없을 때만)
- **Response**: `{session_id, anon_user_id, locale, state}`

### `GET /sessions/{id}`
세션 상세. `team1` / `outputs` / `validations` / `debate_rounds` 전체 포함.

### `DELETE /sessions/{id}` → 204
세션 + cascading 관련 행(idea_specs, agent_outputs, session_events, validations, debate_rounds) 전부 삭제.

### `POST /sessions/{id}/idea`
Team 1 시작. 아이디어 입력.
- **Body**: `{"idea": {"one_liner": "...", "problem": "...", ...}}`
- **허용 상태**: `initiated`, `team1_awaiting_user`
- **Response**: 업데이트된 SessionDetail

### `POST /sessions/{id}/answers`
Team 1 추가 질문 답변.
- **Body**: `{"answers": {"q1": "...", "q2": "..."}}`
- **허용 상태**: `team1_awaiting_user` 전용

### `POST /sessions/{id}/advance`
다음 팀 파이프라인을 백그라운드 실행.
- **허용 상태**: `team1_complete` / `team2_complete` / `team3_complete` / `team4_complete`
- **거부 상태** (409): IN_PROGRESS 상태 또는 그 외
- **응답 전 pre-transition**: `team1_complete → team2_analysis` 등으로 상태를 먼저 commit → 중복 `/advance` 방어(H-3)

### `POST /sessions/{id}/recover`
`aborted` / `failed` 세션 복구.
- **Body**: `{"action": "restart" | "redesign" | "manual_approve"}`
  - `restart`: `session_events`를 역순 스캔하여 마지막 `*_complete`로 복귀 (H-P7-2)
  - `redesign`: `team1_awaiting_user`로 복귀 (아이디어 수정 가능)
  - `manual_approve`: 현재 MVP에서 미구현 (422 반환)
- **허용 상태**: `aborted`, `failed`

### `GET /sessions/{id}/cost` → CostSummary
세션별 토큰/비용 집계.
```json
{
  "total_cost_usd": 1.234567,
  "limit_usd": 30.0,
  "usage_pct": 4.12,
  "total_input_tokens": 45000,
  "total_output_tokens": 12000,
  "by_agent": [
    {"agent_name": "Team2_Market", "calls": 2, "input_tokens": ..., "output_tokens": ..., "cost_usd": ...},
    ...
  ]
}
```

### `GET /sessions/{id}/outputs/{output_id}` → AgentOutputDetail
특정 에이전트 산출물 상세 (Markdown 본문 + structured JSON + references).

---

## 3. SSE — Real-time Events

### `GET /sessions/{id}/events`
Server-Sent Events 스트림.
- **Query/Header**: `Last-Event-ID: N` (재연결 시)
- **재전송**: DB `session_events` 테이블에서 `id > N` 레코드 replay 후 실시간 구독
- **재연결 안전**: `subscribe()`가 `replay` 전에 시작 (H-2)

### 이벤트 타입
| 타입 | 발행 시점 | 주요 payload |
|------|----------|-------------|
| `state_changed` | 상태 전이 시 | `{from, to}` |
| `agent_started` | 에이전트 호출 직전 | `{agent, attempt}` |
| `agent_completed` | 에이전트 응답 후 | `{agent, attempt, output_id, cost_usd}` |
| `validation_result` | Team 2-2/3-2/4-4 판정 후 | `{target_agent, total_score, passed, must_fix_top3}` |
| `rework_required` | 반려 시 | `{target_agent, attempt, must_fix_top3}` |
| `session_completed` | Team 5 성공 | `{report_output_id, total_cost_usd}` |
| `session_aborted` | 3회 반려 / 비용 초과 | `{reason, best_output_id?, best_score?}` |
| `state_noop` | 같은 상태로 transition 호출 | 디버깅용 |
| `error` | 기타 오류 | `{message}` |

---

## 4. Reports

### `GET /sessions/{id}/report.md` → text/markdown
최종 보고서 Markdown 다운로드.

### `GET /sessions/{id}/report.docx` → application/vnd.openxmlformats-officedocument.wordprocessingml.document
DOCX (python-docx, 한글 지원, 코드 블록 Consolas 처리 M-P7-2).

### `GET /sessions/{id}/report.pdf` → application/pdf
서버사이드 PDF. WeasyPrint 필요. 미설치 시 **501 Not Implemented** + 설치 가이드 반환.
→ 실질적으로는 웹 UI의 **Ctrl+P → "PDF로 저장"**을 권장.

### `GET /sessions/{id}/financial.xlsx` → application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
Team 3 재무 모델 XLSX (Summary/Financials/KillCriteria 3시트, openpyxl).

---

## 5. 오류 응답

모든 에러는 FastAPI 기본 포맷:
```json
{"detail": "설명 문자열"}
```

| 상태코드 | 의미 |
|----------|------|
| 401 | `sf_anon_id` 쿠키 없음 |
| 403 | 다른 anon_user의 세션 접근 |
| 404 | 세션·출력·보고서 미존재 |
| 409 | 현재 상태에서 허용되지 않은 전이 |
| 422 | 복구 불가 (예: `restart` 시 *_complete 이벤트 없음) |
| 501 | PDF 생성 백엔드 미설치 |
| 500 | 내부 오류 (구조화 로그 확인) |

---

## 6. HTTP → DB → Event 체인 예시

**시나리오: Team 2 파이프라인 실행**

1. Client: `POST /sessions/{id}/advance` (state=team1_complete)
2. Server:
   - Validate `IN_PROGRESS_STATES` guard
   - `transition(TEAM2_ANALYSIS)` + commit
   - `background.add_task(_run_team2_in_background)`
   - Return SessionDetail (state=team2_analysis)
3. Background task:
   - Open new DB session via `sessionmaker()`
   - `ensure_within_budget()` — $30 체크
   - `run_team2_pipeline` → `run_with_validation` loop (max 3)
     - Each attempt: transition → agent_started 이벤트 → LLM call → agent_completed 이벤트 → validator → validation_result 이벤트 → passed? pass 상태 transition : rework 상태 transition + rework_required 이벤트
   - On exception: `_mark_session_failed` (fresh session, state=FAILED, session_aborted 이벤트)
4. Client SSE: receives live events as they're published

---

## 7. 클라이언트 사용 예시

### cURL
```bash
# 세션 생성
curl -c cookies.txt -X POST http://localhost:8000/sessions \
  -H "Content-Type: application/json" \
  -d '{"locale":"ko"}'

# 아이디어 제출
curl -b cookies.txt -X POST http://localhost:8000/sessions/SESSION_ID/idea \
  -H "Content-Type: application/json" \
  -d '{"idea":{"one_liner":"AI 문항 SaaS"}}'

# 상태 조회
curl -b cookies.txt http://localhost:8000/sessions/SESSION_ID

# SSE 구독 (터미널 지원)
curl -b cookies.txt -N http://localhost:8000/sessions/SESSION_ID/events

# 보고서 다운로드
curl -b cookies.txt http://localhost:8000/sessions/SESSION_ID/report.md -o report.md
curl -b cookies.txt http://localhost:8000/sessions/SESSION_ID/report.docx -o report.docx
curl -b cookies.txt http://localhost:8000/sessions/SESSION_ID/financial.xlsx -o model.xlsx
```

### JavaScript (브라우저)
```typescript
// apps/web/src/lib/api.ts 참조
import { api } from "@/lib/api";

const session = await api.createSession("ko");
await api.submitIdea(session.session_id, { one_liner: "..." });
const detail = await api.getSession(session.session_id);
const cost = await api.getCost(session.session_id);
```

---

## 8. 버전

API 버전: v0.1.0 (Phase 0~8 구현, Real LLM 모드 검증은 Phase 8 Real E2E에서 수행).
