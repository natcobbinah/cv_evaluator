from __future__ import annotations

import logging
import time
from collections import deque
from typing import Deque

from flask import Flask, jsonify, request

from .config import Config
from .extensions import csrf
from .logging_utils import configure_json_logging
from .routes import main_bp


def create_app(config_object: type[Config] | None = None) -> Flask:
    configure_json_logging()

    app = Flask(__name__)
    app.config.from_object(config_object or Config)

    app.logger.handlers.clear()
    app.logger.propagate = True
    app.logger.setLevel(logging.INFO)
    request_store: dict[str, Deque[float]] = {}

    csrf.init_app(app)

    app.register_blueprint(main_bp)

    @app.before_request
    def request_observability_and_limit():
        client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
        now = time.time()
        window = app.config["RATE_LIMIT_WINDOW_SECONDS"]
        max_requests = app.config["RATE_LIMIT_MAX_REQUESTS"]

        bucket = request_store.setdefault(client_ip, deque())
        cutoff = now - window
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= max_requests:
            app.logger.warning(
                "rate_limit_block method=%s path=%s ip=%s requests=%s window=%s",
                request.method,
                request.path,
                client_ip,
                len(bucket),
                window,
            )
            return jsonify(error="Too many requests. Please retry shortly."), 429

        bucket.append(now)
        app.logger.info(
            "request method=%s path=%s ip=%s ua=%s",
            request.method,
            request.path,
            client_ip,
            (request.user_agent.string or "")[:160],
        )

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self' https://cdn.jsdelivr.net; "
            "img-src 'self' data:; "
            "form-action 'self'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    return app
