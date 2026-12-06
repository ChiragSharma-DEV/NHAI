from __future__ import annotations


class IdGenerator:
    """Deterministic per-document ID generator for Evidence and Fact rows."""

    def __init__(self, document_id: str) -> None:
        self.document_id = document_id
        self._ev_counter = 0
        self._ft_counter = 0

    def next_ev(self) -> str:
        self._ev_counter += 1
        return f"EV-{self.document_id}-{self._ev_counter:05d}"

    def next_ft(self) -> str:
        self._ft_counter += 1
        return f"FT-{self.document_id}-{self._ft_counter:05d}"
