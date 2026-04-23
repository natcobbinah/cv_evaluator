import json
import logging

from app.logging_utils import JsonFormatter


def test_json_formatter_emits_parseable_payload():
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="cv_evaluator.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=12,
        msg="request processed",
        args=(),
        exc_info=None,
    )

    line = formatter.format(record)
    payload = json.loads(line)

    assert payload["logger"] == "cv_evaluator.test"
    assert payload["level"] == "INFO"
    assert payload["message"] == "request processed"
    assert "timestamp" in payload
    assert "module" in payload
    assert "function" in payload
    assert "line" in payload
