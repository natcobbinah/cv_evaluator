from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EvaluationResult:
    score: int
    notes: list[str]


def evaluate_ui_and_security(html: str, response_headers: dict[str, str]) -> EvaluationResult:
    score = 0
    notes: list[str] = []

    ui_markers = [
        "glass-panel",
        "viewport",
        "file-dropzone",
        "hero-grid",
        "results-grid",
        "font-family",
    ]
    present_ui = sum(1 for marker in ui_markers if marker in html)
    score += min(50, present_ui * 8)
    if present_ui >= 4:
        notes.append("UI includes responsive layout, glass panels, and clear form/result sections.")

    security_markers = [
        "csrf-token",
        "X-Frame-Options",
        "Content-Security-Policy",
    ]
    present_security = 0
    for marker in security_markers:
        if marker == "csrf-token" and marker in html:
            present_security += 1
        if marker != "csrf-token" and marker in response_headers:
            present_security += 1
    score += min(50, present_security * 15)
    if present_security >= 3:
        notes.append("Security controls include CSRF coverage and browser hardening headers.")

    score = min(100, score)
    return EvaluationResult(score=score, notes=notes)
