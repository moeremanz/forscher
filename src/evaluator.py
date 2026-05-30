"""
Forscher — Cycle Evaluator

Tracks screening cycle performance over time:
pairs screened, passes, alert types, LLM cost estimates.
"""

import json
import os
from datetime import datetime


def default_state() -> dict:
    return {
        "total_cycles": 0,
        "total_pairs_screened": 0,
        "total_analyses": 0,
        "actionable_count": 0,
        "observe_count": 0,
        "skipped_count": 0,
        "last_run": None,
        "cycle_history": [],
    }


def load_state(path: str) -> dict:
    """Load state from JSON file."""
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default_state()


def save_state(path: str, state: dict):
    """Save state to JSON file."""
    with open(path, "w") as f:
        json.dump(state, f, indent=2)


def record_cycle(state: dict, screened: int, analyzed: int,
                 actionable: int, observe: int, skipped: int) -> dict:
    """
    Record a screening cycle result.

    Returns updated state dict.
    """
    now = datetime.utcnow().isoformat()

    state["total_cycles"] += 1
    state["total_pairs_screened"] += screened
    state["total_analyses"] += analyzed
    state["actionable_count"] += actionable
    state["observe_count"] += observe
    state["skipped_count"] += skipped
    state["last_run"] = now

    # Keep last 100 cycles in history
    state["cycle_history"].append({
        "time": now,
        "screened": screened,
        "analyzed": analyzed,
        "actionable": actionable,
        "observe": observe,
        "skipped": skipped,
    })
    if len(state["cycle_history"]) > 100:
        state["cycle_history"] = state["cycle_history"][-100:]

    return state


def get_summary(state: dict) -> str:
    """Generate a summary string from state."""
    total = state.get("total_cycles", 0)
    if total == 0:
        return "No cycles recorded yet."

    rate = (state.get("actionable_count", 0) / max(state.get("total_analyses", 1), 1)) * 100

    lines = [
        f"Total cycles:     {total}",
        f"Pairs screened:   {state.get('total_pairs_screened', 0)}",
        f"LLM analyses:     {state.get('total_analyses', 0)}",
        f"Actionable:       {state.get('actionable_count', 0)} ({rate:.0f}%)",
        f"Observe:          {state.get('observe_count', 0)}",
        f"Skipped:          {state.get('skipped_count', 0)}",
    ]
    return "\n".join(lines)
