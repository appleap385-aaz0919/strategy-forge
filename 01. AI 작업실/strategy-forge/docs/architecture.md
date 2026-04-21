# StrategyForge — Architecture

> 10개 AI 에이전트가 상태 머신 기반 오케스트레이터로 협업하여 신사업 보고서를 생성하는 시스템.
> 로컬 단일 프로세스 구조. 외부 인프라(Docker/Redis/Postgres) 없이 Python + Node만으로 실행.

---

## 1. 상위 구조

```mermaid
flowchart LR
  subgraph Client["🖥 브라우저"]
    UI[Next.js 14 App Router]
    SSE[EventSource hook]
  end

  subgraph Server["🐍 FastAPI (uvicorn)"]
    API[REST Routers]
    Orch[Orchestrator<br/>State Machine]
    Agents[10 Agents]
    Bus[In-memory<br/>Event Bus]
    LLM[LLM Client<br/>Mock/Real]
  end

  subgraph Storage["💾 Local"]
    DB[(SQLite<br/>aiosqlite)]
    FS[Local FS<br/>storage/artifacts]
  end

  subgraph External["🌐 Anthropic"]
    Claude[Claude Opus 4.7]
  end

  UI -->|REST| API
  SSE -->|GET /events| API
  API --> Orch
  Orch --> Agents
  Agents --> LLM
  LLM -.Mock.-> LLM
  LLM -->|Real| Claude
  Orch --> Bus
  Bus --> SSE
  Orch --> DB
  Agents --> DB
  API --> FS
```

---

## 2. 세션 상태 머신 (16개 상태)

```mermaid
stateDiagram-v2
  [*] --> initiated
  initiated --> team1_intake : POST /idea
  team1_intake --> team1_awaiting_user : need_more_info
  team1_intake --> team1_complete : complete
  team1_awaiting_user --> team1_intake : POST /answers
  team1_complete --> team2_analysis : POST /advance

  team2_analysis --> team2_validation
  team2_validation --> team2_complete : passed
  team2_validation --> team2_rework : rejected
  team2_rework --> team2_analysis
  team2_complete --> team3_feasibility : POST /advance

  team3_feasibility --> team3_validation
  team3_validation --> team3_complete : passed
  team3_validation --> team3_rework : rejected
  team3_rework --> team3_feasibility
  team3_complete --> team4_debate : POST /advance

  team4_debate --> team4_validation
  team4_validation --> team4_complete : passed
  team4_validation --> team4_rework : rejected
  team4_rework --> team4_debate
  team4_complete --> team5_reporting : POST /advance

  team5_reporting --> completed
  completed --> [*]

  initiated --> aborted
  team2_rework --> aborted : 3 rejects
  team3_rework --> aborted : 3 rejects
  team4_rework --> aborted : 3 rejects
  aborted --> [*]

  team1_intake --> failed : exception
  team2_analysis --> failed : exception
  team3_feasibility --> failed : exception
  team4_debate --> failed : exception
  team5_reporting --> failed : exception
  failed --> [*]
```

전이 테이블: `src/strategy_forge/state.py::ALLOWED_TRANSITIONS`.

---

## 3. 10개 에이전트 & 파이프라인

```mermaid
flowchart TB
  U([사용자 아이디어]) --> T1[Team 1<br/>요구사항 인테이크]
  T1 -->|complete| T2[Team 2<br/>시장성 분석]
  T1 -.need_more_info.-> T1Q{추가 질문}
  T1Q -->|답변| T1

  T2 --> T22[Team 2-2<br/>검증]
  T22 -->|passed| T3[Team 3<br/>사업성 검토]
  T22 -.rejected.-> T2

  T3 --> T32[Team 3-2<br/>검증]
  T32 -->|passed| T4[Team 4 토론<br/>5라운드]
  T32 -.rejected.-> T3

  T4 --> T41[Team 4-1<br/>정공법]
  T4 --> T42[Team 4-2<br/>파괴적 혁신]
  T4 --> T43[Team 4-3<br/>플랫폼]
  T41 --> T44S[Team 4-4<br/>라운드 스코어러]
  T42 --> T44S
  T43 --> T44S
  T44S -->|90점 도달| T44F[Team 4-4<br/>최종 검증]
  T44S -.계속.-> T4
  T44F -->|passed| T5[Team 5<br/>최종 보고서]
  T44F -.rejected.-> T4

  T5 --> R([Markdown/PDF/DOCX])
```

**반려 한도**: Team 2/3/4 각 **3회** 후 `aborted`.
**토론 상한**: 1회 토론당 **5 라운드**, 90점 조기 종료.
**재토론 상한**: Team 4-4 rejection 시 전체 토론 재실행, **3회** 한도.

---

## 4. 이벤트 흐름 (SSE)

```mermaid
sequenceDiagram
  participant W as Web (EventSource)
  participant A as FastAPI SSE endpoint
  participant B as In-memory Bus
  participant D as SQLite
  participant O as Orchestrator

  W->>A: GET /sessions/{id}/events<br/>Last-Event-ID: 42
  A->>B: subscribe(session_id)
  A->>D: SELECT events WHERE id > 42
  D-->>A: rows
  A-->>W: SSE: replay events 43..99

  O->>D: INSERT SessionEvent
  O->>B: publish(envelope)
  B-->>A: queue.put(envelope)
  A-->>W: SSE: event 100 (live)

  Note over W,A: Client disconnect
  W->>A: Reconnect with Last-Event-ID: 100
```

**중요 동작** (H-2 fix): subscribe가 **replay 전에** 시작 → 경주 window에서 이벤트 유실 없음.

---

## 5. 비용 상한 & Race 방지

```mermaid
flowchart LR
  subgraph Pipeline["각 파이프라인 루프"]
    Start([attempt 시작]) --> Guard{ensure_within_budget}
    Guard -->|current < $30| LLM[LLM 호출]
    Guard -->|current ≥ $30| Abort[state=ABORTED<br/>flush + publish]
    Abort --> Raise([CostLimitExceeded<br/>파이프라인 중단])
    LLM --> Save[DB 저장<br/>+ total_cost_usd 갱신]
  end
```

**H-P7-1 보강**:
- 이미 ABORTED 상태면 즉시 `raise` (중복 이벤트 방지)
- 상태 변경 후 **명시적 `db.flush()`** → publish 실패해도 상태 유실 없음

---

## 6. 저장소 모델 (6개 테이블)

```mermaid
erDiagram
  sessions ||--o{ idea_specs : "1:N"
  sessions ||--o{ agent_outputs : "1:N"
  sessions ||--o{ validations : "1:N"
  sessions ||--o{ debate_rounds : "1:N"
  sessions ||--o{ session_events : "1:N"

  sessions {
    string id PK
    string anon_user_id
    string locale
    string state
    int total_input_tokens
    int total_output_tokens
    numeric total_cost_usd
  }
  idea_specs {
    string id PK
    string session_id FK
    string status
    jsonb spec
    jsonb questions
    jsonb accumulated_answers
    int attempt
  }
  agent_outputs {
    string id PK
    string session_id FK
    string agent_name
    int attempt
    text content_md
    jsonb structured
    int input_tokens
    int output_tokens
    numeric cost_usd
  }
  validations {
    string id PK
    string session_id FK
    string target_agent
    int total_score
    bool passed
    jsonb must_fix_top3
  }
  debate_rounds {
    string id PK
    string session_id FK
    int debate_attempt
    int round_num
    jsonb team_scores
    jsonb strategies
  }
  session_events {
    int id PK
    string session_id FK
    string event_type
    jsonb payload
  }
```

---

## 7. 주요 드리프트 (plan.md §12)

| ID | 원안 | 현재 | 이유 |
|----|------|------|------|
| D-01 | Docker Compose | 직접 실행 | 사용자 요청 |
| D-02 | PostgreSQL | SQLite | D-01 파생 |
| D-03 | Redis PubSub | 인메모리 Bus | D-01 파생 |
| D-04 | MinIO | 로컬 FS | D-01 파생 |
| D-05 | arq | BackgroundTasks | 단일 프로세스 |
| D-06 | Alembic | `create_all()` | Phase 8에 도입 (진행 중) |
| D-07 | next-intl | 미도입 | 복잡도 관리 (Phase 8+) |

**원안 복귀 경로**: `.env`의 `DATABASE_URL` / `EVENT_BUS` / `STORAGE_BACKEND` 3개 스위치만 교체하면 PostgreSQL + Redis + MinIO 스택으로 이행 가능.

---

## 8. 신뢰도 게이트

| 수준 | 조치 |
|------|------|
| 반려 한도 | Team 2/3/4 각 3회 |
| 토론 라운드 상한 | 5 (하드캡) |
| 조기 종료 점수 | 90점 |
| 비용 상한 | 세션당 $30 |
| 타임아웃 | 3600초 |
| Idempotency | (session_id, agent_name, attempt_no) 조합 |
| 예외 복구 | `_run_pipeline_safely` + `_mark_session_failed` → `FAILED` + `session_aborted` 이벤트 |
| 세션 격리 | anon_user_id 쿠키 검증, 타 세션 접근 403 |
