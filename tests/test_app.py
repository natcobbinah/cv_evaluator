from io import BytesIO

from pypdf import PdfWriter
from itsdangerous import URLSafeSerializer


def build_pdf_bytes(text: str = "Sample resume") -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_homepage_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Job Application Optimizer" in body
    assert "glassmorphism" in body.lower()
    assert "csrf-token" in body


def test_security_headers_present(client):
    response = client.get("/")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_analysis_route_with_mocked_service(client, monkeypatch):
    import app.routes.main as main_routes

    class DummyReport:
        def __init__(self):
            self.match_score = 86
            self.executive_summary = "Strong role fit."
            self.strengths = ["Relevant Python experience."]
            self.keyword_gaps = ["airflow", "fastapi"]
            self.tailoring_suggestions = ["Add role-specific impact bullets."]
            self.ats_tips = ["Keep the resume single-column."]

        def model_dump(self):
            return {
                "match_score": self.match_score,
                "executive_summary": self.executive_summary,
                "strengths": self.strengths,
                "keyword_gaps": self.keyword_gaps,
                "tailoring_suggestions": self.tailoring_suggestions,
                "ats_tips": self.ats_tips,
            }

    class DummyResume:
        def __init__(self):
            self.name = "Alex Example"
            self.email = "alex@example.com"
            self.phone = "+1 555 010 1234"
            self.skills = ["python", "flask"]

        def model_dump(self):
            return {
                "name": self.name,
                "email": self.email,
                "phone": self.phone,
                "education": [],
                "experience": [],
                "skills": self.skills,
            }

    class DummyResult:
        def __init__(self):
            self.resume_text = "sample"
            self.resume = DummyResume()
            self.report = DummyReport()
            self.llm_used = False
            self.fallback_used = False

        def model_dump(self):
            return {
                "resume_text": self.resume_text,
                "resume": self.resume.model_dump(),
                "report": self.report.model_dump(),
                "llm_used": self.llm_used,
                "fallback_used": self.fallback_used,
            }

    monkeypatch.setattr(main_routes, "get_llm_client", lambda: None)
    monkeypatch.setattr(main_routes, "analyze_resume_submission", lambda uploaded_file, job_description, client=None: DummyResult())

    pdf_bytes = build_pdf_bytes()
    data = {
        "resume": (BytesIO(pdf_bytes), "resume.pdf"),
        "job_description": """We need a Flask developer with Python, API design, security, testing, and deployment experience.
        The role involves building secure web apps, improving UX, and working with modern frontend patterns.
        """,
    }
    response = client.post("/", data=data, content_type="multipart/form-data")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Optimization Report" in body
    assert "86" in body
    assert "Alex Example" in body


def test_export_report_download(client):
    serializer = URLSafeSerializer(client.application.config["SECRET_KEY"], salt="analysis-report")
    payload = serializer.dumps(
        {
            "resume_text": "Sample resume text",
            "resume": {
                "name": "Alex Example",
                "email": "alex@example.com",
                "phone": "+1 555 000 1111",
                "education": [],
                "experience": [],
                "skills": ["python", "flask"],
            },
            "report": {
                "match_score": 91,
                "executive_summary": "Strong fit for target role.",
                "strengths": ["Strong Python background."],
                "keyword_gaps": ["airflow"],
                "tailoring_suggestions": ["Add delivery impact metrics."],
                "ats_tips": ["Keep clear section headings."],
            },
            "llm_used": True,
            "fallback_used": False,
        }
    )
    response = client.post("/export-report", data={"payload": payload})
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/markdown")
    assert "attachment; filename=resume_optimization_report.md" in response.headers["Content-Disposition"]
    body = response.get_data(as_text=True)
    assert "# Resume Optimization Report" in body
    assert "Match score: 91/100" in body


def test_rate_limit_blocks_when_exceeded(app):
    app.config["RATE_LIMIT_MAX_REQUESTS"] = 2
    app.config["RATE_LIMIT_WINDOW_SECONDS"] = 120
    local_client = app.test_client()

    first = local_client.get("/")
    second = local_client.get("/")
    third = local_client.get("/")

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
