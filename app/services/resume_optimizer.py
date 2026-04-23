from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from llama_index.llms.groq import Groq
from llama_index.readers.file import PDFReader
from pydantic import BaseModel, Field


logger = logging.getLogger("cv_evaluator.optimizer")
DEFAULT_LLM_ATTEMPTS = 3


class ExperienceItem(BaseModel):
    company_name: str = Field(description="The name of the company where the candidate worked")
    job_title: str = Field(description="The candidate's job title at the company")
    start_date: Optional[str] = Field(default=None, description="The start date of the job")
    end_date: Optional[str] = Field(default=None, description="The end date of the job")


class EducationItem(BaseModel):
    degree: str = Field(description="The name of the degree or certification")
    institution: str = Field(description="The name of the university or school")
    graduation_year: Optional[int] = Field(default=None, description="The year the candidate completed their degree")


class ResumeData(BaseModel):
    name: str = Field(description="The full name of the candidate")
    email: str = Field(description="The candidate's email address")
    phone: str = Field(description="The candidate's phone number")
    education: list[EducationItem] = Field(default_factory=list, description="The candidate's education history")
    experience: list[ExperienceItem] = Field(default_factory=list, description="The candidate's work experience")
    skills: list[str] = Field(default_factory=list, description="The candidate's technical or professional skills")


class OptimizationReport(BaseModel):
    match_score: int = Field(description="Overall resume-to-job alignment score from 0 to 100")
    executive_summary: str = Field(description="Short summary of the candidate's fit for the target role")
    strengths: list[str] = Field(default_factory=list, description="Existing resume strengths relevant to the job")
    keyword_gaps: list[str] = Field(default_factory=list, description="Important job keywords currently missing from the resume")
    tailoring_suggestions: list[str] = Field(default_factory=list, description="Actionable edits to better tailor the resume to the role")
    ats_tips: list[str] = Field(default_factory=list, description="Formatting and structure advice to improve ATS compatibility")


class AnalysisResult(BaseModel):
    resume_text: str
    resume: ResumeData
    report: OptimizationReport
    llm_used: bool = False
    fallback_used: bool = False


class StructuredExtractionError(RuntimeError):
    pass


def extract_resume_text(uploaded_file: Any) -> str:
    temp_path = Path("temp_resume.pdf")
    try:
        if hasattr(uploaded_file, "save"):
            uploaded_file.save(temp_path)
        elif hasattr(uploaded_file, "getbuffer"):
            temp_path.write_bytes(uploaded_file.getbuffer())
        else:
            stream = getattr(uploaded_file, "stream", uploaded_file)
            if hasattr(stream, "seek"):
                stream.seek(0)
            temp_path.write_bytes(stream.read())

        reader = PDFReader()
        documents = reader.load_data(str(temp_path))
        if not documents:
            raise ValueError("Could not read text from the uploaded PDF.")

        resume_text = documents[0].text.strip()
        if not resume_text:
            raise ValueError("Could not read text from the uploaded PDF.")
        return resume_text
    finally:
        temp_path.unlink(missing_ok=True)


def _emit_telemetry(event: str, stage: str, **fields: Any) -> None:
    payload = {"event": event, "stage": stage, **fields}
    logger.info("optimizer_telemetry=%s", json.dumps(payload, default=str))


def _llm_structured_call(
    *,
    client: Any,
    stage: str,
    validator: type[BaseModel],
    content: str,
    max_attempts: int = DEFAULT_LLM_ATTEMPTS,
) -> BaseModel:
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        _emit_telemetry("llm_attempt", stage, attempt=attempt)
        try:
            structured_llm = client.as_structured_llm(validator)
            response = structured_llm.complete(content)
            validated = validator.model_validate_json(getattr(response, "text", ""))
            _emit_telemetry("llm_attempt_success", stage, attempt=attempt)
            return validated
        except Exception as exc:
            last_error = exc
            _emit_telemetry(
                "llm_attempt_failure",
                stage,
                attempt=attempt,
                error_type=type(exc).__name__,
                error=str(exc)[:260],
            )

    raise StructuredExtractionError(
        f"Failed to produce valid structured output for stage '{stage}' after {max_attempts} attempts."
    ) from last_error


def _llm_complete_json_call(
    *,
    client: Any,
    stage: str,
    prompt: str,
    validator: type[BaseModel],
    max_attempts: int = DEFAULT_LLM_ATTEMPTS,
) -> BaseModel:
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        _emit_telemetry("llm_attempt", stage, attempt=attempt)
        try:
            structured_llm = client.as_structured_llm(validator)
            response = structured_llm.complete(prompt)
            validated = validator.model_validate_json(getattr(response, "text", ""))
            _emit_telemetry("llm_attempt_success", stage, attempt=attempt)
            return validated
        except Exception as exc:
            last_error = exc
            _emit_telemetry(
                "llm_attempt_failure",
                stage,
                attempt=attempt,
                error_type=type(exc).__name__,
                error=str(exc)[:260],
            )

    raise StructuredExtractionError(
        f"Failed to produce valid structured output for stage '{stage}' after {max_attempts} attempts."
    ) from last_error


def _llm_resume_data(resume_text: str, client: Any) -> ResumeData: 
    return _llm_structured_call(
        client=client,
        stage="resume_extraction",
        validator=ResumeData,
        content=resume_text,
        max_attempts=int(os.getenv("LLM_MAX_ATTEMPTS", DEFAULT_LLM_ATTEMPTS)),
    )


def _llm_report(resume_data: ResumeData, job_description: str, client: Any) -> OptimizationReport:
    prompt = f"""
You are a resume optimization assistant.

Here is a job description the candidate is interested in:

{job_description}

Here is the candidate's resume in structured form:
{json.dumps(resume_data.model_dump(), indent=2)}

Return only valid JSON with this exact schema:
{json.dumps(OptimizationReport.model_json_schema(), indent=2)}

Guidance for your response:
- Score resume-to-job alignment from 0 to 100.
- Keep executive_summary concise and specific.
- Provide actionable strengths, keyword gaps, tailoring suggestions, and ATS tips.
- Do not include markdown or extra text before/after the JSON object.
    """

    return _llm_complete_json_call(
        client=client,
        stage="optimization_report",
        prompt=prompt,
        validator=OptimizationReport,
        max_attempts=int(os.getenv("LLM_MAX_ATTEMPTS", DEFAULT_LLM_ATTEMPTS)),
    )


def analyze_resume_submission(uploaded_file: Any, job_description: str) -> AnalysisResult:
    resume_text = extract_resume_text(uploaded_file)
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    if not api_key:
        raise RuntimeError("Missing GROQ_API_KEY. Set it in your environment to analyze resumes.")

    client = Groq(model=model, api_key=api_key)

    try:
        resume_data = _llm_resume_data(resume_text, client)
        report = _llm_report(resume_data, job_description, client)
        return AnalysisResult(
            resume_text=resume_text,
            resume=resume_data,
            report=report,
            llm_used=True,
            fallback_used=False,
        )
    except Exception as exc:
        _emit_telemetry(
            "llm_failure",
            "pipeline",
            reason=str(exc)[:260],
            error_type=type(exc).__name__,
        )
        raise StructuredExtractionError(
            f"LLM analysis failed while processing the resume submission: {type(exc).__name__}: {str(exc)[:260]}"
        ) from exc
