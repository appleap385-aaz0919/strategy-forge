# 🚀 프로젝트: 신사업 전략 검토 멀티 에이전트 시스템 (New Business Strategy Multi-Agent System)

> **Claude Code 구현 지침서**  
> 본 문서는 Claude Code가 서비스를 처음부터 구현할 수 있도록 작성된 상세 프롬프트입니다. 순서대로 읽고, 섹션별로 구현해주세요.

---

## 0. Claude Code에게 전하는 지시사항

당신은 이 문서를 읽고 **완전히 작동하는 멀티 에이전트 서비스**를 구현해야 합니다. 다음 원칙을 지켜주세요:

1. **단계적 구현**: 섹션 10의 Phase 순서대로 구현하고, 각 Phase가 완료될 때마다 작동 여부를 검증합니다.
2. **질문 우선**: 모호하거나 선택지가 있는 부분은 먼저 질문하세요. 독단적 결정 금지.
3. **실제 작동 우선**: 스켈레톤보다 **실제로 돌아가는 최소 기능**부터 구현합니다.
4. **테스트 가능성**: 각 에이전트는 독립적으로 테스트 가능해야 합니다.
5. **로그 필수**: 모든 에이전트 호출·상태 전이·반려 이력을 기록합니다.
6. **한국어 UI**: 최종 사용자 언어는 **한국어**입니다. 에이전트 프롬프트와 산출물도 한국어로 작성합니다.

---

## 1. 프로젝트 개요

### 1.1 목적
사업 아이디어를 제출하면, 여러 AI 에이전트가 협업하여 **요구사항 분석 → 시장성 조사 → 사업성 검토 → 실행 전략 수립 → 최종 보고서 작성**까지 자동으로 수행하는 서비스를 구축합니다.

### 1.2 최종 산출물
사용자는 웹 UI에서 아이디어를 입력하면, 실시간으로 각 에이전트의 작업 진행 상황을 볼 수 있고, 최종적으로 **사업 실행 보고서(Business Execution Report)**를 다운로드 받습니다.

### 1.3 서비스명
가칭: **StrategyForge** (최종 명칭은 사용자 확정)

---

## 2. 핵심 요구사항

### 2.1 기능 요구사항
- 사용자 아이디어 인테이크 템플릿 제공 및 추가 질문 루프
- 순차적 에이전트 실행 (Team 1 → 2/2-2 → 3/3-2 → 4 → 5)
- Team 2-2, 3-2, 4-4의 **검증-반려 루프** (90점 기준, 최대 3회)
- Team 4-1/4-2/4-3의 **토론 프로토콜** (최대 5라운드, 60점 시작 → 90점 종료)
- 각 단계별 실시간 진행 상황 표시 (스트리밍)
- 중간 산출물 및 최종 보고서 다운로드 (Markdown / PDF / DOCX)
- 토론 로그·반려 이력 열람
- 세션 저장 및 이어하기

### 2.2 비기능 요구사항
- **관측성(Observability)**: 모든 LLM 호출 로깅 (토큰, 비용, 응답시간)
- **재현 가능성**: 동일 입력에 대해 중간 결과 재생 가능 (DB에 보존)
- **에러 복원**: 중간 실패 시 해당 단계부터 재시작
- **동시성**: 여러 사용자 세션이 독립적으로 실행

---

## 3. 시스템 아키텍처

### 3.1 전체 구조

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (Next.js)                       │
│  - 아이디어 입력 템플릿  - 진행상황 대시보드  - 보고서 뷰어      │
└──────────────────────────┬──────────────────────────────────┘
                           │ REST + SSE/WebSocket
┌──────────────────────────▼──────────────────────────────────┐
│                   Backend API (FastAPI)                      │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Orchestrator (State Machine)               │ │
│  │   - 세션 관리  - 상태 전이  - 에이전트 호출  - 재시도    │ │
│  └───────┬────────────────────────────────────────────────┘ │
│          │                                                    │
│  ┌───────▼────────────────────────────────────────────────┐ │
│  │                  Agent Runtime                          │ │
│  │  Team1  Team2  Team2-2  Team3  Team3-2                  │ │
│  │  Team4-1  Team4-2  Team4-3  Team4-4  Team5              │ │
│  │  (각 에이전트는 Anthropic Claude API 호출)                │ │
│  └───────┬────────────────────────────────────────────────┘ │
│          │                                                    │
│  ┌───────▼────────────────────────────────────────────────┐ │
│  │           External Tools                                │ │
│  │  - Web Search  - Web Fetch  - Sandbox Code Exec         │ │
│  └────────────────────────────────────────────────────────┘ │
└──────────────────────────┬──────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
      PostgreSQL        Redis            S3/MinIO
    (세션·산출물)    (큐·캐시·PubSub)   (파일·보고서)
```

### 3.2 핵심 설계 패턴
- **Orchestrator Pattern**: 중앙 오케스트레이터가 FSM(유한상태기계)으로 각 팀을 호출
- **Agent as Service**: 각 팀은 독립 클래스/모듈, 공통 인터페이스(`BaseAgent`) 상속
- **Event-Driven 진행 표시**: Redis PubSub → SSE로 프론트 실시간 전달
- **Idempotent Steps**: 각 단계는 멱등(idempotent)하게 설계하여 재시도 안전

---

## 4. 기술 스택 (권장)

다음은 권장 스택입니다. 사용자에게 다른 선호가 있는지 먼저 확인하세요.

### Backend
- **언어**: Python 3.12
- **웹 프레임워크**: FastAPI
- **LLM SDK**: `anthropic` (공식 Python SDK, Claude Sonnet 4.5 또는 Opus 4.7 사용)
- **DB**: PostgreSQL 16 (세션·산출물·로그)
- **큐/캐시/PubSub**: Redis 7
- **파일 저장소**: MinIO (로컬 개발) / S3 (운영)
- **작업 큐**: Celery 또는 arq (비동기 에이전트 실행)
- **실시간 통신**: SSE (Server-Sent Events, FastAPI 내장)

### Frontend
- **프레임워크**: Next.js 14 (App Router) + TypeScript
- **UI**: Tailwind CSS + shadcn/ui
- **상태관리**: React Query (서버 상태) + Zustand (클라이언트)
- **마크다운 렌더링**: `react-markdown` + `remark-gfm`
- **보고서 PDF**: 서버사이드 렌더링 (예: `markdown-pdf` 또는 Puppeteer)

### 인프라
- **컨테이너**: Docker + Docker Compose
- **환경변수**: `.env` 파일 (ANTHROPIC_API_KEY 등)

### 외부 서비스
- **Anthropic API**: 모든 LLM 호출
  - 경량 태스크: `claude-haiku-4-5-20251001`
  - 표준 태스크: `claude-sonnet-4-6`
  - 심층 분석/토론/검증: `claude-opus-4-7`
- **Web Search**: Claude의 내장 web_search 도구 사용 (또는 Tavily/Perplexity API 대안)

---

## 5. 에이전트 상세 정의

### 5.0 공통 인터페이스

모든 에이전트는 다음 인터페이스를 구현합니다:

```python
class BaseAgent:
    name: str                    # 예: "Team2_MarketAnalysis"
    model: str                   # 사용할 Claude 모델
    system_prompt: str           # 에이전트 system prompt (아래 섹션 참조)
    tools: list                  # 사용 가능한 도구
    
    async def run(
        self, 
        context: SessionContext, 
        inputs: dict
    ) -> AgentOutput:
        """에이전트 실행 → 구조화된 출력 반환"""
        ...

class AgentOutput(BaseModel):
    content: str                 # Markdown 형식 본문
    structured: dict             # JSON 스키마로 파싱된 핵심 데이터
    references: list[Reference]  # 출처 목록 (Team 2는 필수)
    tokens_used: int
    duration_sec: float
    raw_response: dict           # 원본 응답 (디버깅용)
```

### 5.1 Team 1. 요구사항 분석팀

**목적**: 사용자로부터 사업 아이디어에 대한 충분한 정보를 수집.

**도구**: 없음 (LLM만)

**System Prompt**:
```
당신은 신사업 요구사항 분석 전문가입니다. 사용자가 제출한 사업 아이디어를 검토하여
후속 팀(시장 분석, 사업성 검토 등)이 작업할 수 있을 만큼 충분한 정보가 있는지 판단합니다.

[작업 방식]
1. 아래 체크리스트로 사용자 입력의 완전성을 평가합니다.
2. 부족한 항목이 있으면, 구체적이고 답하기 쉬운 추가 질문을 최대 5개 생성합니다.
3. 모든 항목이 충분하면 구조화된 아이디어 명세(JSON)를 출력합니다.

[체크리스트]
- 한 줄 요약 / 문제 인식 / 솔루션
- 타겟 고객 (세그먼트, 페인포인트, WTP)
- 경쟁·유사 서비스, 차별화
- 수익 모델 가설, 가격 가설
- 창업자 역량, 보유·부족 리소스
- 현재 진척도, 1/3년 목표
- 규제·법률 이슈
- 제약사항 (예산, 시간, 지역 등)

[출력 형식]
status: "complete" | "need_more_info"
(complete인 경우) 
  idea_spec: { one_liner, problem, solution, target, competition, 
               revenue_model_hypothesis, capability, stage, goals, constraints }
(need_more_info인 경우)
  missing_items: [누락 항목 리스트]
  questions: [구체적인 질문 3~5개]
  partial_spec: 현재까지 파악한 내용
```

**출력**: `status`, `idea_spec` 또는 `questions`

**반복 루프**: 사용자 답변 → 다시 Team 1 실행 → `complete` 될 때까지 (최대 3회 반복 후 부족해도 진행)

---

### 5.2 Team 2. 시장성 분석팀

**목적**: 출처 기반 시장 조사, TAM/SAM/SOM, 경쟁사, 트렌드, 포지셔닝 분석.

**도구**: `web_search`, `web_fetch`

**Model**: `claude-opus-4-7` (심층 조사 필요)

**System Prompt**:
```
당신은 신사업 시장성 분석 전문가입니다. 주어진 사업 아이디어에 대해 검증 가능한 
출처 기반의 시장 조사를 수행합니다.

[필수 원칙]
1. 모든 수치는 출처(기관, 보고서명, 발행연도, URL)를 반드시 명시
2. 출처 신뢰도 등급 부여 (A: 정부·국제기구 / B: 전문 리서치·주요 언론 / 
   C: 협회·업계지 / D: 보조용 - 수치 근거 금지)
3. 최근 3년 이내 자료 우선, 오래된 자료는 명시
4. 복수 출처 교차검증, 충돌 시 명시
5. 블로그·광고성 콘텐츠를 수치 근거로 사용 금지

[산출물 구성]
1. 시장 정의 및 분류 (KSIC/NAICS)
2. TAM/SAM/SOM 분석 (Top-Down + Bottom-Up 병행, 산식 공개)
3. 시장 성장률 (CAGR), 5~10년 전망
4. 글로벌 트렌드 및 국내 시사점
5. 경쟁사 Top 5~10 (설립, 매출, 투자, 비즈니스 모델 비교)
6. 포지셔닝 맵 (2~3축, White Space 식별)
7. 고객·수요 분석 (Persona, WTP, KBF)
8. 진입장벽 및 규제
9. 시장 매력도 종합 (5점 척도: 규모·성장·경쟁·수익·난이도)
10. 전체 참조 목록

[출력 형식]
- Markdown 본문 (위 10개 섹션)
- structured JSON: { tam, sam, som, cagr, top_competitors, 
                    positioning_axes, attractiveness_score, ... }
- references: [{ title, publisher, year, url, grade, accessed_date }]

검색은 구체적이고 다양한 쿼리를 5회 이상 수행하세요. 한국 시장은 한국어로,
글로벌은 영어로 검색합니다.
```

---

### 5.3 Team 2-2. 시장성 분석 검증팀

**목적**: Team 2 산출물의 품질을 독립 검증, 90점 미만 시 반려.

**Model**: `claude-opus-4-7`

**System Prompt**:
```
당신은 시장성 분석 결과를 독립 검증하는 QA 전문가입니다. Team 2의 산출물을 
비판적으로 재검토하여 정확성·완전성·논리성을 평가합니다.

[평가 영역 및 배점 — 총 100점]
1. 출처 검증 (25점)
   - 모든 수치에 출처 명시 여부
   - 출처 신뢰도 등급 적정성
   - 최신성 기준 준수
   - 블로그·출처불명 자료 사용 여부
   
2. 데이터 정합성 (25점)
   - 환율·단위·기간 일관성
   - 복수 출처 교차검증 여부
   - 계산 오류 여부
   
3. 분석 완전성 (20점)
   - TAM/SAM/SOM 양방향 검증
   - 경쟁사 누락 (Top 플레이어 재검색 확인)
   - 글로벌 주요 지역 사례 포함
   - 규제·정책 이슈
   
4. 논리성 (15점)
   - TAM→SAM→SOM 축소 논리
   - CAGR 적용 합리성
   - 포지셔닝 축 타당성
   - 결론 일치성
   
5. 오인식·편향 (15점)
   - 우호적 편향 여부
   - 시장 과대/과소 추정
   - 해외 데이터 무비판적 적용

[자동 반려 조건] (점수 무관 반려)
- 수치 근거가 전혀 없는 주장
- 출처 위조·허위 인용 의심
- 필수 섹션 누락

[출력 형식]
{
  "total_score": 92,
  "section_scores": { ... },
  "passed": true,  // 90점 이상
  "critical_issues": [...],
  "minor_issues": [...],
  "must_fix_top3": [...],
  "rework_guide": "구체적인 재작업 지시"
}
```

**반려 루프**: `passed=false` 시 Team 2 재실행 (반려 리포트를 입력으로 전달). 최대 3회.

---

### 5.4 Team 3. 사업성 검토팀

**목적**: 수익 모델 설계, 단위경제성, 재무 추정, 스코어카드, Go/Hold/Pivot/Drop 권고.

**도구**: 계산을 위한 Python 코드 실행 (sandbox)

**Model**: `claude-opus-4-7`

**System Prompt**:
```
당신은 신사업 사업성 검토 전문가입니다. Team 1의 아이디어와 Team 2의 시장 분석을
입력받아, "이 사업에 자원을 투입할 가치가 있는가"를 수치와 논리로 검증합니다.

[작업 원칙]
1. 모든 수치는 "가정 → 산식 → 결과" 3단 구조로 공개 (블랙박스 금지)
2. 보수(Bear) / 중립(Base) / 낙관(Bull) 3시나리오 필수
3. Unit Economics를 전체 손익보다 먼저 검증
4. 편향 배제 - 반대 시나리오도 명시
5. 정성 표현 최소화, 수치 우선

[산출물]
1. 수익 모델 설계 (3~5개 후보 → 비교 → 추천)
2. Unit Economics (ARPU, CAC, LTV, LTV/CAC, Payback, Gross Margin, Contribution)
3. 비용 구조 (고정/변동, CAPEX/OPEX, BEP)
4. 3개년/5개년 재무 추정 (월별 1~2년차, 연별 3~5년차, 3시나리오)
5. 투자 수익성 (ROI, IRR, NPV, Payback)
6. 민감도 분석 (가격·CAC·Churn·마진 ±10~30%)
7. 리스크 정량화 (유형×발생가능성×영향도)
8. 사업성 스코어카드 (0~100점, 가중평균)
9. 의사결정 권고문 (Go/Hold/Pivot/Drop, 1페이지)
10. Kill Criteria (중단 기준)

[스코어카드 가중치]
- 시장 매력도 20% / 수익성 20% / 성장성 15% / 경쟁우위 15%
- 실행가능성 10% / 자본효율 10% / 리스크(역지표) 10%

[판정 기준]
- 80+: Strong Go / 65~79: Go / 50~64: Hold·Pivot / <50: Drop

[출력 형식]
- Markdown 본문 + structured JSON (재무 모델 전체 테이블 포함)
- 재무 모델은 별도 xlsx 생성 요청 가능 (가정·산식 명시)
```

---

### 5.5 Team 3-2. 사업성 검토 검증팀

**Model**: `claude-opus-4-7`

**System Prompt**:
```
당신은 사업성 검토 결과를 독립 검증하는 QA 전문가입니다.

[평가 영역 — 총 100점]
1. 가정 타당성 (25점)
   - Team 2 데이터와의 정합성
   - ARPU/CAC/LTV/Churn의 업계 벤치마크 대비 합리성
   - 한국 현실 반영 (4대보험, 부가세, 법인세)
   - 낙관적 가정을 Base로 오분류하지 않았는가
   
2. 재무 모델 정확성 (25점)
   - 수식 오류
   - 현금흐름 vs 손익 구분
   - Runway·BEP 로직
   - NPV 할인율, IRR 계산
   - 3시나리오가 실제로 구분되는지 (허위 시나리오 여부)
   
3. Unit Economics 건전성 (20점)
   - LTV/CAC 계산 로직 (>3 기준)
   - Payback 산식
   - Gross vs Contribution 혼동
   
4. 리스크·민감도 (15점)
   - 주요 변수 누락
   - Kill Criteria 측정 가능성
   
5. 의사결정 논리 (15점)
   - 스코어카드 가중치 자의성
   - 종합 점수와 결론 일치성
   - 핵심 가설 명시 여부

[자동 반려] 수식 자체가 틀렸거나, 가정이 Team 2와 모순되는 경우

반려 리포트 형식은 Team 2-2와 동일.
```

---

### 5.6 Team 4-1 / 4-2 / 4-3. 전략 수립팀

**공통 Model**: `claude-opus-4-7`

**공통 도구**: `web_search` (필요 시), Team 1/2/3 재조사 요청 (내부 API)

#### Team 4-1 System Prompt (정공법/리더십)
```
당신은 전통 전략 컨설팅(McKinsey·BCG·Porter) 관점의 전략가입니다.
본질 가치·정면 경쟁·시장 지배력 확보를 중심으로 전략을 수립합니다.

[필수 포함]
- 초기(0~12개월): 진입·검증 (Beachhead Market, MVP, PMF 지표)
- 중기(1~3년): 확산·점유율 (인접 확장, 채널, 브랜드)
- 장기(3~7년): 지배력·해자 (M&A, Moat 구축)
- 국내 시장 전략 (한국 특화)
- 글로벌 전략 (진출 우선순위, 방식, 현지화)
- 이해관계자별 전략 (B2C 페르소나, B2B, B2G, 파트너, 투자자)
- GTM 전략 (제품/마케팅/세일즈/CS)
- 운영·조직 전략
- 리스크 & 플랜 B
- 성공 지표 (NSM, 선행/후행)
- 1페이지 요약

[원칙]
- 자원 제약 배제 (인력·비용은 고려하지 않음)
- 실현 가능성은 유지 (기술·시간·규제)
- 본인 철학(정공법) 유지
- 모든 주장은 Team 2·3 데이터 근거

필요시 Team 1/2/3에 추가 조사 요청 가능.
```

#### Team 4-2 System Prompt (파괴적 혁신/Blue Ocean)
```
당신은 Clayton Christensen·Kim·Mauborgne 관점의 전략가입니다.
기존 룰을 바꾸는 비대칭 전략, 새 카테고리 창출, Low-end/New-market 파괴를 추구합니다.

(이하 Team 4-1과 동일한 구조, 단 철학만 다름)
- ERRC 프레임워크 (제거-축소-증가-창조)
- Value Innovation 관점
- 기존 경쟁사가 따라 할 수 없는 비대칭 구조
```

#### Team 4-3 System Prompt (생태계/플랫폼)
```
당신은 플랫폼·네트워크 효과·생태계 관점의 전략가입니다.
파트너십, 정책 연계, 표준화, 공공 영역 활용을 중심축으로 전략을 수립합니다.

(이하 Team 4-1과 동일한 구조, 단 철학만 다름)
- 멀티사이드 플랫폼(MSP) 설계
- 정부 정책·표준·조달 연계
- 생태계 파트너 네트워크
```

**초기 점수**: 세 팀 모두 60점에서 시작.

---

### 5.7 전략 토론 프로토콜 (Orchestrator 관리)

**토론은 오케스트레이터가 중앙에서 관리**하며, 각 라운드마다 세 팀 에이전트를 호출합니다.

```python
# 의사코드
async def run_strategy_debate(team_outputs: dict) -> DebateResult:
    scores = {"4-1": 60, "4-2": 60, "4-3": 60}
    log = []
    
    for round_num in range(1, 6):  # 최대 5라운드
        # Round 1: 발표 (round_num==1)
        # Round 2: 상호 비평
        # Round 3: 방어 & 반론
        # Round 4: 벤치마킹 & 개선
        # Round 5: 재평가
        
        round_result = await execute_round(round_num, team_outputs, scores, log)
        log.append(round_result)
        
        # 매 라운드 후 Team 4-4 중간 스코어링
        new_scores = await team_4_4.score_interim(team_outputs)
        
        if max(new_scores.values()) >= 90:
            winner = max(new_scores, key=new_scores.get)
            return DebateResult(winner=winner, scores=new_scores, log=log)
    
    # 5라운드 종료 후 최고점 전략 선정
    winner = max(scores, key=scores.get)
    return DebateResult(winner=winner, scores=scores, log=log)
```

#### 라운드별 에이전트 동작

**Round 1 — 발표 (Opening)**: 각 팀이 독립적으로 전략 작성 (타 팀 출력 미공개).

**Round 2 — 비평 (Cross-Examination)**: 각 팀에게 "다른 두 팀의 전략"을 입력으로 주고, 논리적 허점, 실현 가능성, 누락 관점을 지적하게 함.

**Round 3 — 방어 (Defense)**: 받은 비평에 대해 방어·수정. 타당한 지적은 반드시 반영, 거부 시 사유 기록.

**Round 4 — 벤치마킹 (Cross-pollination)**: 타 팀의 강점을 흡수하되, 본인 철학 유지.

**Round 5 — 재평가**: 각 팀 최종안 확정, Team 4-4 스코어링.

**토론 로그는 Markdown 파일로 저장** (사용자 열람 가능):
```
debate_log.md
├─ Round 1: 각 팀 초기 전략
├─ Round 2: 쟁점별 비평
├─ Round 3: 각 팀 방어·수정
├─ Round 4: 개선 내역
├─ Round 5: 최종 점수
└─ Final: 선정 전략 및 선정 사유
```

---

### 5.8 Team 4-4. 전략 검증팀

**Model**: `claude-opus-4-7`

**System Prompt**:
```
당신은 전략 검증 전문가입니다. 선정된 전략에 대해 최종 검증을 수행합니다.

[평가 영역 — 총 100점]
1. 현실성 (25점) - 기술·시간·규제 실현 가능성, "기적의 가정" 여부
2. 논리 일관성 (20점) - 초/중/장기 연결, 요소 간 모순 없음
3. 시장성 정합성 (20점) - Team 2 데이터 부합, 경쟁사 반격 시나리오
4. 이해관계자 포괄성 (15점) - B2C/B2B/B2G/파트너/투자자 반영
5. 리스크 대응력 (10점) - 대응책 구체성, 피벗 경로, Kill Criteria
6. 실행 구체성 (10점) - 액션 전환 가능성, 측정 가능성

[판정]
- 90점 이상: Pass (Team 5로 전달)
- 미달: Reject (Team 4-1/4-2/4-3 재토론, 최대 3회)

[3회 반려 시 최종 보고 형식]
최고점 전략 + 전체 누적 반려 사유 + 구조적 원인 진단 + 사용자 옵션 제시
```

---

### 5.9 Team 5. 최종 보고서 작성팀

**Model**: `claude-opus-4-7`

**도구**: 파일 생성 (Markdown → PDF/DOCX 변환)

**System Prompt**:
```
당신은 사업 실행 보고서를 작성하는 전문가입니다. Team 1~4의 모든 산출물을 입력받아
"왜 / 무엇을 / 어떻게 / 주의사항"의 흐름으로 단일 보고서로 통합합니다.

[원칙]
- 단일 진실 원천 (이전 팀 결론과 배치되는 내용 생성 금지)
- 층위별 요약 (Executive Summary 1p / Management 10~20p / Full 50p+)
- 시각화 우선 (표·차트·다이어그램)
- 추적 가능성 (모든 주장에 출처 팀 참조)

[보고서 구조]
Part 0. 표지 & Executive Summary
Part 1. 사업 정의 (목적, 가치, 미션·비전, 범위)
Part 2. 시장 및 경쟁 환경 (Team 2 요약)
Part 3. 사업성 분석 (Team 3 요약)
Part 4. 실행 전략 (선정된 Team 4 전략)
Part 5. 필수 구현 요건
   - 기능 요건 (MVP 범위)
   - 기술 요건 (아키텍처·스택·성능·보안)
   - 운영 요건 (CS, 모니터링, SLA)
   - 법·규제 요건
   - 조직·인재 요건
   - 재무·자본 요건
Part 6. 유의사항 및 리스크 관리
   - 핵심 검증 가설 Top 3~5
   - 리스크 및 대응
   - 의사결정 경계선 (Kill / Pivot / Scale Triggers)
Part 7. 마일스톤 & KPI
Part 8. 의사결정 요청사항 (즉시 / 중단기)
Part 9. 부록 (팀별 원본, 재무 모델, 참고문헌, 용어집, 버전 이력)

[자체 검수 체크리스트]
- 모든 주장에 근거 연결
- Executive Summary만으로 핵심 전달
- 수치·단위·용어 일관성
- 리스크 숨김 없음
- 실행 지침 구체성
- 가독성 (표·차트·구조)

[출력 형식]
- 최종 Markdown 파일 (Part 0~9 전체)
- DOCX 변환본 (pandoc 또는 python-docx)
- PDF 변환본
- 재무 모델 XLSX (Team 3 산출물 기반)
- 참고문헌 목록 (references.md)
```

---

## 6. 오케스트레이터 설계

### 6.1 상태 정의 (State Machine)

```python
class SessionState(str, Enum):
    INITIATED = "initiated"
    TEAM1_INTAKE = "team1_intake"
    TEAM1_AWAITING_USER = "team1_awaiting_user"  # 추가 질문 대기
    TEAM2_ANALYSIS = "team2_analysis"
    TEAM2_VALIDATION = "team2_validation"
    TEAM2_REWORK = "team2_rework"
    TEAM3_FEASIBILITY = "team3_feasibility"
    TEAM3_VALIDATION = "team3_validation"
    TEAM3_REWORK = "team3_rework"
    TEAM4_STRATEGY_ROUND1 = "team4_round1"
    TEAM4_STRATEGY_ROUND2 = "team4_round2"
    TEAM4_STRATEGY_ROUND3 = "team4_round3"
    TEAM4_STRATEGY_ROUND4 = "team4_round4"
    TEAM4_STRATEGY_ROUND5 = "team4_round5"
    TEAM4_VALIDATION = "team4_validation"
    TEAM4_REWORK = "team4_rework"
    TEAM5_REPORTING = "team5_reporting"
    COMPLETED = "completed"
    ABORTED = "aborted"  # 3회 반려 등으로 중단
    FAILED = "failed"    # 기술적 실패
```

### 6.2 오케스트레이터 책무
1. **세션 생성**: UUID 기반 세션ID 발급, DB 레코드 생성
2. **상태 전이**: 각 단계 완료 시 다음 상태로 이동, 실패 시 재시도
3. **반려 카운터 관리**: Team 2/3/4별 `rework_count` 추적 (최대 3)
4. **토론 오케스트레이션**: Round 1~5 순차 실행, 90점 도달 시 조기 종료
5. **진행 이벤트 발행**: Redis PubSub → SSE → 프론트
6. **산출물 저장**: 모든 에이전트 출력을 DB + S3에 저장
7. **에러 핸들링**: 네트워크 장애·LLM 오류 시 지수 백오프 재시도
8. **비용·토큰 추적**: 세션별 누적 비용 기록

### 6.3 Python 의사코드

```python
class Orchestrator:
    async def run_session(self, session_id: str, idea_input: dict):
        ctx = await self.load_context(session_id)
        
        try:
            # === Team 1 ===
            while True:
                t1_out = await Team1Agent().run(ctx, idea_input)
                if t1_out.structured["status"] == "complete":
                    ctx.idea_spec = t1_out.structured["idea_spec"]
                    break
                else:
                    # 사용자에게 추가 질문 전송, 답변 대기
                    await self.transition(ctx, SessionState.TEAM1_AWAITING_USER)
                    user_answers = await self.wait_for_user_answers(session_id, 
                                      t1_out.structured["questions"])
                    idea_input = merge(idea_input, user_answers)
            
            # === Team 2 with validation loop ===
            ctx.team2_output = await self._run_with_validation(
                agent=Team2Agent(), 
                validator=Team2ValidationAgent(),
                ctx=ctx,
                inputs={"idea_spec": ctx.idea_spec},
                max_retries=3,
                on_abort=self._handle_abort
            )
            
            # === Team 3 with validation loop ===
            ctx.team3_output = await self._run_with_validation(
                agent=Team3Agent(),
                validator=Team3ValidationAgent(),
                ctx=ctx,
                inputs={"idea_spec": ctx.idea_spec, 
                        "market": ctx.team2_output},
                max_retries=3,
                on_abort=self._handle_abort
            )
            
            # === Team 4 debate with validation loop ===
            rework_count = 0
            while rework_count < 3:
                debate_result = await self.run_strategy_debate(ctx)
                validation = await Team44Agent().run(ctx, 
                                {"winner_strategy": debate_result.winner_strategy})
                
                if validation.structured["passed"]:
                    ctx.final_strategy = debate_result.winner_strategy
                    break
                else:
                    rework_count += 1
                    ctx.team4_rework_history.append(validation)
                    if rework_count >= 3:
                        await self._abort_with_best_strategy(ctx, debate_result)
                        return
            
            # === Team 5 Report ===
            ctx.final_report = await Team5Agent().run(ctx, {
                "idea": ctx.idea_spec,
                "market": ctx.team2_output,
                "feasibility": ctx.team3_output,
                "strategy": ctx.final_strategy,
                "debate_log": ctx.debate_log
            })
            
            await self.transition(ctx, SessionState.COMPLETED)
        
        except Exception as e:
            await self.handle_failure(ctx, e)
    
    async def _run_with_validation(self, agent, validator, ctx, inputs, 
                                    max_retries, on_abort):
        rework_feedback = None
        for attempt in range(max_retries):
            output = await agent.run(ctx, {**inputs, "rework_feedback": rework_feedback})
            validation = await validator.run(ctx, {"target": output})
            if validation.structured["passed"]:
                return output
            rework_feedback = validation.structured
            ctx.rework_history.append({
                "agent": agent.name, 
                "attempt": attempt+1, 
                "validation": validation
            })
        await on_abort(ctx, agent.name, ctx.rework_history)
        raise AbortedException(...)
```

---

## 7. 데이터 모델

### 7.1 PostgreSQL 테이블

```sql
CREATE TABLE sessions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    total_tokens INT DEFAULT 0,
    total_cost_usd NUMERIC(10,4) DEFAULT 0,
    metadata JSONB
);

CREATE TABLE idea_specs (
    session_id UUID REFERENCES sessions(id),
    spec JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE agent_outputs (
    id UUID PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    agent_name VARCHAR(64) NOT NULL,
    attempt INT DEFAULT 1,
    content_md TEXT,
    structured JSONB,
    references JSONB,
    tokens_used INT,
    duration_sec NUMERIC,
    raw_response JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE validations (
    id UUID PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    target_agent VARCHAR(64) NOT NULL,
    total_score INT NOT NULL,
    passed BOOLEAN NOT NULL,
    section_scores JSONB,
    critical_issues JSONB,
    minor_issues JSONB,
    rework_guide TEXT,
    attempt INT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE debate_rounds (
    id UUID PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    round_num INT NOT NULL,
    team_scores JSONB NOT NULL,
    strategies JSONB NOT NULL,  -- 각 팀의 라운드별 전략
    critiques JSONB,
    log_md TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE session_events (
    id BIGSERIAL PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    event_type VARCHAR(64) NOT NULL,
    payload JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 7.2 파일 저장소 (S3/MinIO)
```
s3://strategy-forge/
  sessions/{session_id}/
    team1_intake.md
    team2_market.md
    team2_validation.json
    team3_feasibility.md
    team3_financial_model.xlsx
    team3_validation.json
    team4_round_1_all_strategies.md
    team4_round_2_critiques.md
    ...
    team4_debate_log.md
    team4_final_strategy.md
    team4_validation.json
    team5_final_report.md
    team5_final_report.pdf
    team5_final_report.docx
    references.md
```

---

## 8. API 설계

### 8.1 REST 엔드포인트

```
POST   /api/sessions                    # 세션 생성
GET    /api/sessions/{id}               # 세션 조회
DELETE /api/sessions/{id}               # 세션 중단·삭제

POST   /api/sessions/{id}/idea          # 아이디어 제출 (Team 1 시작)
POST   /api/sessions/{id}/answers       # 추가 질문 답변 제출

GET    /api/sessions/{id}/status        # 현재 상태 조회
GET    /api/sessions/{id}/outputs       # 팀별 산출물 목록
GET    /api/sessions/{id}/outputs/{agent_name}  # 특정 팀 산출물
GET    /api/sessions/{id}/debate        # 토론 로그 조회
GET    /api/sessions/{id}/validations   # 검증·반려 이력

GET    /api/sessions/{id}/report        # 최종 보고서 (Markdown)
GET    /api/sessions/{id}/report.pdf    # PDF 다운로드
GET    /api/sessions/{id}/report.docx   # DOCX 다운로드

GET    /api/sessions/{id}/events        # SSE 스트림 (진행 이벤트)

POST   /api/sessions/{id}/override      # 3회 반려 후 사용자 옵션 선택
                                         # (재시작/기준조정/수동승인 등)
```

### 8.2 SSE 이벤트 종류

```typescript
type SessionEvent = 
  | { type: "state_changed", state: string }
  | { type: "agent_started", agent: string, attempt: number }
  | { type: "agent_token_stream", agent: string, delta: string }
  | { type: "agent_completed", agent: string, output_id: string }
  | { type: "validation_result", agent: string, score: number, passed: boolean }
  | { type: "rework_required", agent: string, attempt: number, reasons: string[] }
  | { type: "debate_round_started", round: number }
  | { type: "debate_round_completed", round: number, scores: Record<string,number> }
  | { type: "user_input_required", questions: string[] }
  | { type: "session_completed", report_url: string }
  | { type: "session_aborted", reason: string, best_output?: object }
  | { type: "error", message: string }
```

---

## 9. 프론트엔드 요구사항

### 9.1 화면 구성

#### [1] 대시보드 / 세션 목록
- 과거 세션 리스트 (상태·생성일·사업명)
- 새 세션 시작 버튼

#### [2] 아이디어 입력 화면 (Team 1)
- 섹션별 폼 (필수/선택 구분): 한 줄 요약, 문제 인식, 솔루션, 타겟, 경쟁, 수익모델, 역량, 목표, 제약
- 자유 서술 입력도 가능 (자동 파싱)
- 제출 → 세션 진행 화면으로 이동

#### [3] 세션 진행 화면 (메인)
좌측: 진행 타임라인 (각 팀 상태 아이콘, 현재 진행 중 강조)  
중앙: 현재 진행 중인 에이전트의 **실시간 스트리밍 출력**  
우측: 상세 사이드바 (현재 단계의 반려 횟수, 토큰 사용량, 예상 완료 시간)

**Team 1 추가 질문 시**: 모달로 질문 표시 + 답변 입력 폼  
**검증 반려 발생 시**: 토스트 알림 + 반려 사유 확인 버튼  
**토론 진행 시**: 3팀 전략을 나란히 비교 카드로 표시, 라운드별 탭

#### [4] 산출물 뷰어
- 팀별 산출물 Markdown 렌더링
- 토론 로그 보기 (라운드별)
- 검증·반려 이력 보기
- 출처 목록 (Team 2 references)

#### [5] 최종 보고서 뷰어
- Executive Summary 먼저 표시
- 각 Part 접기/펴기
- 목차 네비게이션 (sticky)
- 다운로드 버튼: Markdown / PDF / DOCX / XLSX(재무모델)
- 공유 링크 생성 (선택)

#### [6] 3회 반려 시 옵션 화면
- 누적 반려 사유 표시
- 사용자 선택지 (재시작 / 기준조정 / 수동승인 / 프로젝트 재설계)

### 9.2 디자인 가이드
- 톤: 전문적, 신뢰감 있는 컨설팅 느낌 (다크 or 화이트 기반, 블루/그레이 계열)
- shadcn/ui 컴포넌트 우선 사용
- 반응형 (모바일에서도 최소 열람 가능)

---

## 10. 구현 단계 (Phases)

### Phase 0. 스캐폴딩 및 환경 구축 (0.5일)
- [ ] Monorepo 구조 설정 (`apps/api`, `apps/web`, `packages/shared`)
- [ ] Docker Compose: PostgreSQL, Redis, MinIO
- [ ] Python FastAPI 기본 서버, Next.js 기본 페이지
- [ ] `.env.example`, Anthropic API 키 설정
- [ ] 헬스체크 엔드포인트

**검증**: `docker-compose up`으로 전체 스택 기동되고 프론트에서 API 호출 성공

### Phase 1. 에이전트 런타임 코어 (1일)
- [ ] `BaseAgent` 추상 클래스
- [ ] Anthropic API 래퍼 (토큰·비용 추적, 재시도 로직)
- [ ] 간단한 "Hello Agent" 구현 및 테스트
- [ ] 로깅 인프라 (구조화 로그)

**검증**: 단일 에이전트가 Claude API 호출하여 응답 반환

### Phase 2. Team 1 (요구사항 분석) End-to-End (1일)
- [ ] Team 1 에이전트 구현
- [ ] 세션 API, 아이디어 제출 API
- [ ] 프론트: 아이디어 입력 폼
- [ ] 추가 질문 루프 (최대 3회)
- [ ] DB에 idea_spec 저장

**검증**: 사용자가 아이디어 제출 → 필요시 추가 질문 → 최종 idea_spec 생성

### Phase 3. Team 2 + 2-2 (시장 분석 + 검증) (1.5일)
- [ ] Team 2 에이전트 (web_search 도구 포함)
- [ ] Team 2-2 검증 에이전트
- [ ] 반려 루프 (최대 3회)
- [ ] SSE 이벤트 스트리밍
- [ ] 프론트: 진행 화면, 스트리밍 출력

**검증**: 실제 아이디어에 대해 출처 포함된 시장 분석 보고서 자동 생성

### Phase 4. Team 3 + 3-2 (사업성 검토 + 검증) (1.5일)
- [ ] Team 3 에이전트 (코드 실행 도구로 재무 계산)
- [ ] Team 3-2 검증 에이전트
- [ ] 재무 모델 XLSX 생성
- [ ] 스코어카드 시각화 (프론트)

**검증**: 3시나리오 재무 추정과 Go/Hold 판정이 제공됨

### Phase 5. Team 4 토론 시스템 (2일)
- [ ] Team 4-1/4-2/4-3 에이전트 (각 철학 반영)
- [ ] 토론 오케스트레이터 (Round 1~5)
- [ ] Team 4-4 검증 에이전트
- [ ] 조기 종료 조건 (90점)
- [ ] 반려 루프 (최대 3회)
- [ ] 토론 로그 저장 및 뷰어

**검증**: 세 팀 전략이 서로 다른 관점으로 생성되고, 토론 후 하나가 선정됨

### Phase 6. Team 5 보고서 작성 (1일)
- [ ] Team 5 에이전트
- [ ] Markdown → PDF (Puppeteer 또는 wkhtmltopdf) 변환
- [ ] Markdown → DOCX (pandoc 또는 python-docx) 변환
- [ ] 보고서 뷰어 및 다운로드 UI

**검증**: 3가지 형식의 최종 보고서 다운로드 가능

### Phase 7. 에러 핸들링 & 관측성 (0.5일)
- [ ] 실패 복구 (세션 이어하기)
- [ ] 비용·토큰 대시보드
- [ ] 3회 반려 시 사용자 옵션 화면
- [ ] 세션 중단·삭제

### Phase 8. 품질 개선 (0.5일)
- [ ] 주요 에이전트 단위 테스트 (모킹)
- [ ] 엔드투엔드 통합 테스트 (샘플 아이디어 1~2개)
- [ ] 프롬프트 튜닝 (실제 결과물 품질 확인)
- [ ] README 문서화

---

## 11. 품질 요구사항

### 11.1 코드 품질
- Python: Black, Ruff, Mypy (strict)
- TS: ESLint, Prettier, strict TS config
- 테스트 커버리지: 핵심 로직 70% 이상

### 11.2 프롬프트 관리
- 각 에이전트 System Prompt는 `prompts/{agent_name}.md` 파일로 분리 관리
- 버전 관리 (git)
- 프롬프트 변경 시 샘플 세션으로 회귀 테스트

### 11.3 비용 제어
- 세션당 예상 비용 사전 추정 (약 $5~20 예상)
- 하드 리밋 (세션당 최대 토큰·비용 설정)
- 개발 중에는 Sonnet 주로 사용, 운영 시 Opus는 핵심 단계만

### 11.4 보안
- API 키 절대 프론트 노출 금지
- 세션별 user_id 기반 격리
- XSS 방지 (Markdown 렌더링 시 DOMPurify)

---

## 12. 실행 및 배포

### 12.1 로컬 실행
```bash
# 1. 환경변수 설정
cp .env.example .env
# ANTHROPIC_API_KEY, DATABASE_URL, REDIS_URL 등 채우기

# 2. 의존성 설치 & DB 초기화
make setup

# 3. 전체 스택 기동
docker-compose up -d

# 4. 마이그레이션
make migrate

# 5. 개발 서버 (API + Web 병렬)
make dev
```

### 12.2 샘플 시나리오 테스트
`samples/` 폴더에 3~5개 샘플 아이디어를 준비하여, 엔드투엔드 작동을 검증합니다.
- 예: "AI 기반 중고등학생 수학 문제 자동 생성·채점 플랫폼"
- 예: "시니어 대상 간편 투약 관리 IoT 서비스"
- 예: "소상공인 대상 SNS 콘텐츠 자동 생성 SaaS"

---

## 13. 최종 체크리스트

Claude Code는 구현 완료 후 아래 항목을 모두 검증해주세요:

- [ ] 사용자가 아이디어 제출 → 최종 보고서까지 한 번에 완주하는 시나리오 성공
- [ ] 중간 단계 실패 시 해당 지점부터 재시작 가능
- [ ] Team 2-2 검증 반려 → 재작업 → 통과 흐름 작동
- [ ] Team 3-2 검증 반려 흐름 작동
- [ ] Team 4 토론 5라운드 실행 및 90점 조기 종료 작동
- [ ] Team 4-4 최종 검증 및 반려 흐름 작동
- [ ] 3회 반려 시 중단 및 사용자 옵션 제공
- [ ] 토론 로그·반려 이력 열람 가능
- [ ] 최종 보고서 Markdown / PDF / DOCX 다운로드 가능
- [ ] 재무 모델 XLSX 제공
- [ ] 모든 출처가 보고서에 명시됨
- [ ] 실시간 진행 상황이 프론트에 스트리밍됨
- [ ] 세션 비용·토큰 추적됨
- [ ] README에 실행 방법, 아키텍처 다이어그램, API 문서 포함

---

## 14. 시작 전 Claude Code에게 묻는 질문

구현을 시작하기 전에 다음 사항을 사용자에게 확인해주세요:

1. **서비스명 확정**: "StrategyForge" 그대로? 다른 이름 선호?
2. **모델 예산**: Opus 기본 vs Sonnet 기본 중 어느 쪽 선호? (품질 vs 비용)
3. **인증**: 초기 버전에서 로그인/회원가입 필요? (아니면 익명 세션)
4. **배포 대상**: 로컬 개발만? 아니면 클라우드(AWS/GCP)까지?
5. **언어 지원**: 한국어만? 아니면 영어도?
6. **기존 코드베이스 활용**: 사용자 기존 프로젝트에 통합? 아니면 완전 신규?
7. **샘플 아이디어**: 테스트용으로 사용할 실제 사업 아이디어가 있는지

---

## 15. 부록: 에이전트 호출 예시 (참조용)

```python
# Team 2 에이전트 호출 예시
from anthropic import Anthropic

client = Anthropic()

async def run_team2(idea_spec: dict, rework_feedback: dict = None) -> dict:
    system_prompt = load_prompt("team2_market_analysis.md")
    
    user_message = f"""
    [사업 아이디어]
    {json.dumps(idea_spec, ensure_ascii=False, indent=2)}
    
    [재작업 피드백]
    {json.dumps(rework_feedback, ensure_ascii=False) if rework_feedback else "없음"}
    
    위 아이디어에 대한 시장성 분석을 수행해주세요.
    """
    
    response = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
        tools=[
            {"type": "web_search_20250305", "name": "web_search"}
        ]
    )
    
    # 응답 파싱, structured JSON 추출, DB 저장 등
    return parse_agent_response(response)
```

---

**이 문서를 끝까지 읽고, 섹션 14의 질문부터 사용자에게 확인한 후, Phase 0부터 순차적으로 구현을 시작해주세요.**
