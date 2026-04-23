# Job Application Optimizer

A Flask rewrite of the Streamlit job application optimizer, with a glassmorphism UI, secure upload handling, and a Heroku-friendly app factory.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set FLASK_APP=wsgi.py
flask run
```

## Environment variables

- `SECRET_KEY`
- `GROQ_API_KEY` optional; when omitted, the app uses a deterministic local fallback
- `GROQ_MODEL` optional

## Evaluation

```bash
pytest
```
