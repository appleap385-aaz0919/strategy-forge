"""Unit tests for session state transitions."""
from __future__ import annotations

from strategy_forge.state import SessionState, can_transition


def test_allowed_forward() -> None:
    assert can_transition(SessionState.INITIATED, SessionState.TEAM1_INTAKE)
    assert can_transition(SessionState.TEAM1_INTAKE, SessionState.TEAM1_AWAITING_USER)
    assert can_transition(SessionState.TEAM1_INTAKE, SessionState.TEAM1_COMPLETE)


def test_awaiting_user_loop_back() -> None:
    assert can_transition(SessionState.TEAM1_AWAITING_USER, SessionState.TEAM1_INTAKE)


def test_disallowed_direct() -> None:
    assert not can_transition(SessionState.INITIATED, SessionState.TEAM1_COMPLETE)
    assert not can_transition(SessionState.COMPLETED, SessionState.TEAM1_INTAKE)


def test_terminal_states_have_no_transitions() -> None:
    for terminal in (SessionState.COMPLETED, SessionState.ABORTED, SessionState.FAILED):
        for target in SessionState:
            assert not can_transition(terminal, target)
