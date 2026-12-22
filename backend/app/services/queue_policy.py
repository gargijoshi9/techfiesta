"""Pure, deterministic research queue policy shared by live scheduling and simulation."""
from dataclasses import dataclass

@dataclass
class QueueCase:
    code: str
    arrival: float
    flagged: bool
    emergency: bool = False
    bypasses: int = 0
    service: float = 180
    positive: bool | None = None  # evaluation only; never used by choose
    manual_review: bool = False
    urgent: bool = False


def protection(case: QueueCase, now: float, cap: int, max_wait: float) -> str | None:
    if case.bypasses >= cap:
        return "bypass"
    if now - case.arrival >= max_wait:
        return "waiting_time"
    return None


def choose(pending: list[QueueCase], now: float, policy: str, cap: int, max_wait: float) -> tuple[int, str]:
    """Input is sorted by arrival and stable ID; only arrived cases are eligible."""
    if not pending:
        return -1, "empty"
    for i, case in enumerate(pending):
        if case.emergency:
            return i, "emergency"
    for i, case in enumerate(pending):
        if case.urgent:
            return i, "urgent"
    if policy == "fifo" or (policy == "vigil" and cap == 0):
        return 0, "fifo"
    if policy not in ("flags", "vigil"):
        raise ValueError("Unknown queue policy")
    stop = len(pending)
    if policy == "vigil":
        stop = next((i for i, c in enumerate(pending) if protection(c, now, cap, max_wait)), stop)
    for i, case in enumerate(pending[:stop]):
        if case.flagged and not case.manual_review:
            return i, "flagged"
    if policy == "vigil":
        reason = protection(pending[0], now, cap, max_wait)
        if reason:
            return 0, reason
    return 0, "manual_review" if pending[0].manual_review else "fifo"


def displaced_indices(pending: list[QueueCase], index: int, reason: str) -> list[int]:
    # Only routine AI promotions count; clinician priority decisions are excluded.
    return [i for i in range(index) if not pending[i].emergency] if reason == "flagged" else []
