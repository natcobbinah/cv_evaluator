from app.services.evaluation import evaluate_ui_and_security


def test_evaluator_scores_expected_signals():
    html = "<meta name='viewport'><div class='glass-panel file-dropzone hero-grid results-grid'></div><meta name='csrf-token'>"
    headers = {"X-Frame-Options": "DENY", "Content-Security-Policy": "default-src 'self'"}
    result = evaluate_ui_and_security(html, headers)
    assert result.score >= 70
    assert result.notes
