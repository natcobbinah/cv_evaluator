from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileRequired
from wtforms import FileField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length


class ResumeAnalysisForm(FlaskForm):
    resume = FileField(
        "Resume PDF",
        validators=[
            FileRequired(message="Please upload your resume as a PDF."),
            FileAllowed(["pdf"], "Only PDF files are allowed."),
        ],
    )
    job_description = TextAreaField(
        "Job Description",
        validators=[
            DataRequired(message="Paste the job description before analyzing."),
            Length(min=80, max=12000, message="Provide a detailed job description."),
        ],
        render_kw={"rows": 12, "placeholder": "Paste the target job description here..."},
    )
    submit = SubmitField("Analyze Resume")
