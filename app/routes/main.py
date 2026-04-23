from __future__ import annotations

import json

from flask import Blueprint, Response, current_app, jsonify, render_template, request
from itsdangerous import URLSafeSerializer
from pydantic import ValidationError

from ..forms import ResumeAnalysisForm
from ..services.resume_optimizer import AnalysisResult, analyze_resume_submission


main_bp = Blueprint("main", __name__)


def _serializer() -> URLSafeSerializer:
    return URLSafeSerializer(current_app.config["SECRET_KEY"], salt="analysis-report")


def _build_tailored_cv_draft(result: AnalysisResult) -> str:
    report = result.report
    resume = result.resume
    top_skills = resume.skills[:6]
    keyword_targets = report.keyword_gaps[:6]
    experience_titles = [item.job_title for item in resume.experience[:3] if item.job_title]
    education_items = [item.degree for item in resume.education[:2] if item.degree]

    lines: list[str] = []
    lines.append("## Tailored CV Draft")
    lines.append("Use this as a structure and replace the placeholders with your own experience if you have the required skills.")
    lines.append("")
    lines.append("### 1. Professional Summary")
    if top_skills or keyword_targets:
        summary_keywords = ", ".join(top_skills[:3] + keyword_targets[:3])
        lines.append(
            f"Results-oriented professional with experience relevant to the target role, highlighting {summary_keywords}."
        )
    else:
        lines.append("Results-oriented professional with experience aligned to the target role.")
    lines.append("")
    lines.append("### 2. Core Skills")
    if top_skills:
        for skill in top_skills:
            lines.append(f"- {skill}")
    else:
        lines.append("- Add the most relevant skills for the job here")
    if keyword_targets:
        lines.append("- Job keywords to reflect where accurate:")
        for keyword in keyword_targets:
            lines.append(f"  - {keyword}")
    lines.append("")
    lines.append("### 3. Experience")
    if experience_titles:
        for title in experience_titles:
            lines.append(f"- {title}: describe measurable impact, tools used, and outcomes that match the job description.")
    else:
        lines.append("- Add your most relevant role here and focus on achievements, metrics, and tools that match the job.")
    lines.append("- Rewrite each bullet to start with a strong action verb and quantify impact where possible.")
    lines.append("")
    lines.append("### 4. Education")
    if education_items:
        for item in education_items:
            lines.append(f"- {item}")
    else:
        lines.append("- Add your degree, institution, and graduation year if relevant to the role.")
    lines.append("")
    lines.append("### 5. Optional Sections")
    lines.append("- Certifications")
    lines.append("- Projects")
    lines.append("- Publications or portfolio links")
    lines.append("")
    return "\n".join(lines)


def _build_export_markdown(result: AnalysisResult) -> str:
    report = result.report
    resume = result.resume
    lines: list[str] = []
    lines.append("# Resume Optimization Report")
    lines.append("")
    lines.append(f"- Match score: {report.match_score}/100")
    lines.append(f"- Executive summary: {report.executive_summary}")
    lines.append(f"- Name: {resume.name or 'Not detected'}")
    lines.append(f"- Email: {resume.email or 'Not detected'}")
    lines.append(f"- Phone: {resume.phone or 'Not detected'}")
    lines.append("")
    lines.append("## Strengths")
    for item in report.strengths:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## Keyword Gaps")
    if report.keyword_gaps:
        for item in report.keyword_gaps:
            lines.append(f"- {item}")
    else:
        lines.append("- None identified")
    lines.append("")
    lines.append("## Tailoring Suggestions")
    for idx, item in enumerate(report.tailoring_suggestions, start=1):
        lines.append(f"{idx}. {item}")
    lines.append("")
    lines.append(_build_tailored_cv_draft(result))
    lines.append("## ATS Tips")
    for item in report.ats_tips:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


@main_bp.route("/", methods=["GET", "POST"])
def index():
    form = ResumeAnalysisForm()
    result = None
    tailored_cv_draft = None
    has_analysis = False

    if form.validate_on_submit():
        try:
            result = analyze_resume_submission(form.resume.data, form.job_description.data)
            has_analysis = True
        except Exception as exc:
            form.job_description.errors.append(str(exc))

    export_payload = None
    if result:
        export_payload = _serializer().dumps(result.model_dump())
        tailored_cv_draft = _build_tailored_cv_draft(result)

    return render_template(
        "index.html",
        form=form,
        result=result,
        tailored_cv_draft=tailored_cv_draft,
        export_payload=export_payload,
        has_analysis=has_analysis,
        groq_enabled=bool(current_app.config.get("GROQ_API_KEY")),
    )


@main_bp.route("/export-report", methods=["POST"])
def export_report():
    payload = request.form.get("payload", "")
    if not payload:
        return jsonify(error="Missing export payload."), 400

    try:
        parsed = _serializer().loads(payload)
        result = AnalysisResult.model_validate(parsed)
    except (ValidationError, Exception):
        return jsonify(error="Invalid export payload."), 400

    markdown = _build_export_markdown(result)
    return Response(
        markdown,
        mimetype="text/markdown",
        headers={"Content-Disposition": "attachment; filename=resume_optimization_report.md"},
    )

