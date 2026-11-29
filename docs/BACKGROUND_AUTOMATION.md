# Token-Efficient Event-Driven Architecture — AutoRevenue

**Updated:** 2026-11-29

## 1. Zero-Token Polling Principle
- **Cancelled:** Hourly LLM daemon (`task-505`) was cancelled to avoid wasting AI quota on empty polls.
- **Replaced With:** `scripts/event_poller.py` + SQLite (`data/state.db`) for deterministic deduplication and filtering with **0 LLM calls** when `status == "NO_EVENTS"`.
- **AI Trigger Condition:** AI is invoked ONLY when `NEW_EVENTS` > 0 (new qualifying job, client reply, valid order, or complex error).
