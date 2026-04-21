"""Session state machine."""
from __future__ import annotations

from enum import StrEnum


class SessionState(StrEnum):
    INITIATED = "initiated"

    TEAM1_INTAKE = "team1_intake"
    TEAM1_AWAITING_USER = "team1_awaiting_user"
    TEAM1_COMPLETE = "team1_complete"

    TEAM2_ANALYSIS = "team2_analysis"
    TEAM2_VALIDATION = "team2_validation"
    TEAM2_REWORK = "team2_rework"
    TEAM2_COMPLETE = "team2_complete"

    TEAM3_FEASIBILITY = "team3_feasibility"
    TEAM3_VALIDATION = "team3_validation"
    TEAM3_REWORK = "team3_rework"
    TEAM3_COMPLETE = "team3_complete"

    # Phase 5 — strategy debate
    TEAM4_DEBATE = "team4_debate"
    TEAM4_VALIDATION = "team4_validation"
    TEAM4_REWORK = "team4_rework"
    TEAM4_COMPLETE = "team4_complete"

    # Phase 6 — final report
    TEAM5_REPORTING = "team5_reporting"

    COMPLETED = "completed"
    ABORTED = "aborted"
    FAILED = "failed"


ALLOWED_TRANSITIONS: dict[SessionState, set[SessionState]] = {
    SessionState.INITIATED: {SessionState.TEAM1_INTAKE, SessionState.ABORTED},
    SessionState.TEAM1_INTAKE: {
        SessionState.TEAM1_AWAITING_USER,
        SessionState.TEAM1_COMPLETE,
        SessionState.FAILED,
    },
    SessionState.TEAM1_AWAITING_USER: {
        SessionState.TEAM1_INTAKE,
        SessionState.ABORTED,
    },
    SessionState.TEAM1_COMPLETE: {
        SessionState.TEAM2_ANALYSIS,
        SessionState.COMPLETED,
        SessionState.ABORTED,
    },
    SessionState.TEAM2_ANALYSIS: {
        SessionState.TEAM2_VALIDATION,
        SessionState.FAILED,
        SessionState.ABORTED,
    },
    SessionState.TEAM2_VALIDATION: {
        SessionState.TEAM2_COMPLETE,
        SessionState.TEAM2_REWORK,
        SessionState.ABORTED,
        SessionState.FAILED,
    },
    SessionState.TEAM2_REWORK: {
        SessionState.TEAM2_ANALYSIS,
        SessionState.ABORTED,
    },
    SessionState.TEAM2_COMPLETE: {
        SessionState.TEAM3_FEASIBILITY,
        SessionState.COMPLETED,
        SessionState.ABORTED,
    },
    SessionState.TEAM3_FEASIBILITY: {
        SessionState.TEAM3_VALIDATION,
        SessionState.FAILED,
        SessionState.ABORTED,
    },
    SessionState.TEAM3_VALIDATION: {
        SessionState.TEAM3_COMPLETE,
        SessionState.TEAM3_REWORK,
        SessionState.ABORTED,
        SessionState.FAILED,
    },
    SessionState.TEAM3_REWORK: {
        SessionState.TEAM3_FEASIBILITY,
        SessionState.ABORTED,
    },
    SessionState.TEAM3_COMPLETE: {
        SessionState.TEAM4_DEBATE,
        SessionState.COMPLETED,
        SessionState.ABORTED,
    },
    # ---- Phase 5 ----
    SessionState.TEAM4_DEBATE: {
        SessionState.TEAM4_VALIDATION,
        SessionState.FAILED,
        SessionState.ABORTED,
    },
    SessionState.TEAM4_VALIDATION: {
        SessionState.TEAM4_COMPLETE,
        SessionState.TEAM4_REWORK,
        SessionState.ABORTED,
        SessionState.FAILED,
    },
    SessionState.TEAM4_REWORK: {
        SessionState.TEAM4_DEBATE,
        SessionState.ABORTED,
    },
    SessionState.TEAM4_COMPLETE: {
        SessionState.TEAM5_REPORTING,
        SessionState.COMPLETED,
        SessionState.ABORTED,
    },
    # ---- Phase 6 ----
    SessionState.TEAM5_REPORTING: {
        SessionState.COMPLETED,
        SessionState.FAILED,
        SessionState.ABORTED,
    },
    SessionState.COMPLETED: set(),
    SessionState.ABORTED: set(),
    SessionState.FAILED: set(),
}


def can_transition(current: SessionState, target: SessionState) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())
