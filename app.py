import json
import os
import re
import sqlite3
import smtplib
from html import escape
from datetime import datetime
from email.message import EmailMessage
from functools import wraps
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    render_template_string,
    request,
    session,
    url_for,
)


BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "letters.db"
PRODUCT_CONTEXT_PATH = BASE_DIR / "lifevest.md"
ENV_PATH = BASE_DIR / ".env"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file(ENV_PATH)

app = Flask(
    __name__,
    template_folder=str(BASE_DIR),
    static_folder=str(BASE_DIR / "assets"),
    static_url_path="/assets",
)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS form_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT,
            first_name TEXT NOT NULL,
            age INTEGER NOT NULL,
            role TEXT NOT NULL,
            dependents_json TEXT NOT NULL,
            current_weight TEXT NOT NULL,
            horizon_years INTEGER NOT NULL,
            success_vision TEXT,
            ai_response TEXT,
            ai_error TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(form_entries)").fetchall()
    }
    if "ai_response" not in columns:
        conn.execute("ALTER TABLE form_entries ADD COLUMN ai_response TEXT")
    if "ai_error" not in columns:
        conn.execute("ALTER TABLE form_entries ADD COLUMN ai_error TEXT")
    if "email" not in columns:
        conn.execute("ALTER TABLE form_entries ADD COLUMN email TEXT")

    conn.commit()
    conn.close()


FORM_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Future Letter Form</title>
  <style>
    :root {
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #111827;
      --muted: #6b7280;
      --accent: #0f766e;
      --border: #d1d5db;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, sans-serif;
      background: linear-gradient(120deg, #f8fafc, #ecfeff);
      color: var(--text);
      padding: 24px;
    }
    .wrap { max-width: 760px; margin: 0 auto; }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 24px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.04);
    }
    h1 { margin-top: 0; font-size: 1.5rem; }
    p.muted { color: var(--muted); margin-top: 0; }
    label { display: block; font-weight: 600; margin: 14px 0 6px; }
    input[type="text"], input[type="number"], textarea, select {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 0.95rem;
    }
    textarea { min-height: 88px; resize: vertical; }
    .inline { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
    .chips { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 8px; }
    .chip {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: #f9fafb;
    }
    .hint { color: var(--muted); font-size: 0.86rem; margin-top: 4px; }
    .radios { display: flex; gap: 16px; margin-top: 10px; }
    .error {
      margin-bottom: 12px;
      padding: 10px 12px;
      border-radius: 8px;
      border: 1px solid #fecaca;
      background: #fef2f2;
      color: #991b1b;
    }
    button {
      margin-top: 18px;
      background: var(--accent);
      color: #ffffff;
      border: 0;
      padding: 11px 16px;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
    }
    .link { margin-top: 14px; display: inline-block; color: var(--accent); }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>Future Letter Intake</h1>
      <p class="muted">Fill this once. We store your answers and use them to generate your letter.</p>

      {% if error %}
        <div class="error">{{ error }}</div>
      {% endif %}

      <form method="post" action="{{ url_for('submit') }}">
        <label for="first_name">What should we call you?</label>
        <input id="first_name" name="first_name" type="text" required maxlength="60" value="{{ data.get('first_name', '') }}" />

        <label for="age">How old are you today?</label>
        <input id="age" name="age" type="number" required min="1" max="120" value="{{ data.get('age', '') }}" />

        <label for="role">What do you do?</label>
        <input id="role" name="role" type="text" required maxlength="120" placeholder="e.g. Product designer, Teacher, Studio founder" value="{{ data.get('role', '') }}" />

        <label>Who's counting on you?</label>
        <div class="chips">
          <label class="chip"><input type="checkbox" name="dependents" value="partner" {% if 'partner' in data.get('dependents', []) %}checked{% endif %}/>Partner</label>
          <label class="chip"><input type="checkbox" name="dependents" value="kids" {% if 'kids' in data.get('dependents', []) %}checked{% endif %}/>Kids</label>
          <label class="chip"><input type="checkbox" name="dependents" value="parents" {% if 'parents' in data.get('dependents', []) %}checked{% endif %}/>Parents</label>
          <label class="chip"><input type="checkbox" name="dependents" value="siblings" {% if 'siblings' in data.get('dependents', []) %}checked{% endif %}/>Siblings</label>
          <label class="chip"><input type="checkbox" name="dependents" value="no_one_yet" {% if 'no_one_yet' in data.get('dependents', []) %}checked{% endif %}/>No one yet</label>
        </div>
        <div class="inline">
          <div>
            <label for="kids_count">If kids, how many?</label>
            <input id="kids_count" name="kids_count" type="number" min="0" max="20" value="{{ data.get('kids_count', '') }}" />
          </div>
          <div>
            <label for="partner_name">Partner name (optional)</label>
            <input id="partner_name" name="partner_name" type="text" maxlength="60" value="{{ data.get('partner_name', '') }}" />
          </div>
        </div>

        <label for="current_weight">What's one thing weighing on you right now?</label>
        <textarea id="current_weight" name="current_weight" required maxlength="400" placeholder="Be honest - the more specific, the more this letter will mean.">{{ data.get('current_weight', '') }}</textarea>
        <div class="hint">1-2 sentences works best.</div>

        <label>How far ahead do you want to hear from?</label>
        <div class="radios">
          <label><input type="radio" name="horizon_years" value="10" {% if data.get('horizon_years', '10') == '10' %}checked{% endif %}/> 10 years</label>
          <label><input type="radio" name="horizon_years" value="20" {% if data.get('horizon_years') == '20' %}checked{% endif %}/> 20 years</label>
        </div>

        <label for="success_vision">Optional: If you've done right by them 20 years from now, what would that look like?</label>
        <textarea id="success_vision" name="success_vision" maxlength="500">{{ data.get('success_vision', '') }}</textarea>

        <button type="submit">Save form</button>
      </form>

      <a class="link" href="{{ url_for('entries') }}">View saved submissions</a>
    </div>
  </div>
</body>
</html>
"""


ENTRIES_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Saved Entries</title>
  <style>
    body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: #f8fafc; color: #111827; padding: 24px; }
    .wrap { max-width: 900px; margin: 0 auto; }
    .item { background: #fff; border: 1px solid #d1d5db; border-radius: 10px; padding: 14px 16px; margin-bottom: 12px; }
    .muted { color: #6b7280; font-size: 0.9rem; }
    .ai {
      margin-top: 10px;
      padding: 10px 12px;
      border-radius: 8px;
      border: 1px solid #d1d5db;
      background: #f9fafb;
      white-space: pre-wrap;
      line-height: 1.4;
    }
    .error {
      margin-top: 10px;
      padding: 10px 12px;
      border-radius: 8px;
      border: 1px solid #fecaca;
      background: #fef2f2;
      color: #991b1b;
    }
    a { color: #0f766e; }
    form { margin-top: 8px; }
    button {
      background: #0f766e;
      color: #fff;
      border: 0;
      padding: 7px 10px;
      border-radius: 7px;
      cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Saved Submissions</h1>
    <p><a href="{{ url_for('home') }}">Back to form</a></p>
    {% for row in rows %}
      <div class="item">
        <strong>{{ row['first_name'] }}</strong> ({{ row['age'] }}) - {{ row['role'] }}
        <div class="muted">Horizon: {{ row['horizon_years'] }} years - Saved: {{ row['created_at'] }}</div>
        <div>Contact: {{ row['first_name'] }}{% if row['email'] %} - {{ row['email'] }}{% endif %}</div>
        <div>Dependents: {{ row['dependents_summary'] }}</div>
        <div>Weighting on mind: {{ row['current_weight'] }}</div>
        {% if row['success_vision'] %}
          <div>20-year vision: {{ row['success_vision'] }}</div>
        {% endif %}
        {% if row['ai_response'] %}
          <div class="ai"><strong>Gemini response</strong>
{{ row['ai_response'] }}</div>
        {% elif row['ai_error'] %}
          <div class="error">Gemini unavailable: {{ row['ai_error'] }}</div>
        {% endif %}
        <form method="post" action="{{ url_for('reanalyze', entry_id=row['id']) }}">
          <button type="submit">Re-run Gemini</button>
        </form>
      </div>
    {% else %}
      <p>No submissions yet.</p>
    {% endfor %}
  </div>
</body>
</html>
"""

ADMIN_LOGIN_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Admin Login</title>
  <style>
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, sans-serif;
      background: #f8fafc;
      color: #111827;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
    }
    .card {
      width: min(420px, 100%);
      background: #ffffff;
      border: 1px solid #d1d5db;
      border-radius: 12px;
      padding: 22px;
    }
    h1 { margin: 0 0 12px; font-size: 1.35rem; }
    .error {
      color: #991b1b;
      background: #fef2f2;
      border: 1px solid #fecaca;
      border-radius: 8px;
      padding: 8px 10px;
      margin-bottom: 12px;
      font-size: 0.92rem;
    }
    input {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      font-size: 0.95rem;
      margin-bottom: 10px;
      box-sizing: border-box;
    }
    button {
      width: 100%;
      border: 0;
      border-radius: 8px;
      background: #0f766e;
      color: #fff;
      padding: 10px 12px;
      font-weight: 600;
      cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>Admin Login</h1>
    {% if error %}
      <div class="error">{{ error }}</div>
    {% endif %}
    <form method="post" action="{{ url_for('admin_login') }}">
      <input type="password" name="password" placeholder="Admin password" required />
      <button type="submit">Sign in</button>
    </form>
  </div>
</body>
</html>
"""

THANK_YOU_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Thank You</title>
  <style>
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, sans-serif;
      background: linear-gradient(135deg, #f8fafc, #ecfeff);
      color: #111827;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
    }
    .card {
      width: min(720px, 100%);
      background: #ffffff;
      border: 1px solid #d1d5db;
      border-radius: 14px;
      padding: 24px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.05);
    }
    h1 { margin: 0 0 8px 0; font-size: 1.7rem; }
    p { margin: 0 0 12px 0; line-height: 1.5; }
    .muted { color: #6b7280; }
    .actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 14px;
    }
    .btn {
      text-decoration: none;
      border: 0;
      border-radius: 8px;
      padding: 10px 14px;
      font-weight: 600;
      display: inline-block;
    }
    .btn-primary {
      background: #0f766e;
      color: #ffffff;
    }
    .btn-secondary {
      background: #e5e7eb;
      color: #111827;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>Thank you, {{ first_name }}.</h1>
    <p>Your Future Letter form was submitted successfully.</p>
    <p class="muted">We saved your response and started generating your personalized LifeVest-guided output.</p>
    <div class="actions">
      <a class="btn btn-primary" href="{{ url_for('entries') }}">View saved submissions</a>
      <a class="btn btn-secondary" href="{{ url_for('home') }}">Submit another form</a>
    </div>
  </div>
</body>
</html>
"""


def normalize_dependents(raw_list: list[str], kids_count: str, partner_name: str) -> dict:
    clean = {
        "partner": "partner" in raw_list,
        "partner_name": partner_name.strip() if partner_name else "",
        "kids": "kids" in raw_list,
        "kids_count": int(kids_count) if kids_count and kids_count.isdigit() else 0,
        "parents": "parents" in raw_list,
        "siblings": "siblings" in raw_list,
        "no_one_yet": "no_one_yet" in raw_list,
    }
    if clean["no_one_yet"]:
        clean["partner"] = False
        clean["kids"] = False
        clean["parents"] = False
        clean["siblings"] = False
        clean["partner_name"] = ""
        clean["kids_count"] = 0
    return clean


def is_admin_authenticated() -> bool:
    return bool(session.get("is_admin"))


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not is_admin_authenticated():
            session["admin_next"] = request.path
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)

    return wrapped


def summarize_dependents(dep: dict) -> str:
    parts = []
    if dep.get("no_one_yet"):
        return "No one yet"

    if dep.get("partner"):
        partner_line = "Partner"
        if dep.get("partner_name"):
            partner_line += f" ({dep['partner_name']})"
        parts.append(partner_line)
    if dep.get("kids"):
        parts.append(f"Kids ({dep.get('kids_count', 0)})")
    if dep.get("parents"):
        parts.append("Parents")
    if dep.get("siblings"):
        parts.append("Siblings")

    return ", ".join(parts) if parts else "Not specified"


def load_product_context() -> str:
    if not PRODUCT_CONTEXT_PATH.exists():
        return ""
    try:
        return PRODUCT_CONTEXT_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def smtp_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def markdown_to_plain_text(text: str) -> str:
    cleaned = text or ""

    # Remove fenced code blocks while keeping their content.
    cleaned = re.sub(r"```(?:[a-zA-Z0-9_+-]*)?\n?", "", cleaned)

    # Convert markdown headings like ### Heading to plain "Heading".
    cleaned = re.sub(r"^\s{0,3}#{1,6}\s*", "", cleaned, flags=re.MULTILINE)

    # Convert markdown links [label](url) to "label (url)".
    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", cleaned)

    # Remove bold/italic markers.
    cleaned = re.sub(r"(\*\*|__)(.*?)\1", r"\2", cleaned)
    cleaned = re.sub(r"(\*|_)(.*?)\1", r"\2", cleaned)

    # Remove inline code markers.
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)

    # Normalize markdown bullets to plain bullets.
    cleaned = re.sub(r"^\s*[-*]\s+", "- ", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*\d+\.\s+", "- ", cleaned, flags=re.MULTILINE)

    # Collapse excessive blank lines.
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def send_ai_response_email(
    recipient_email: str,
    first_name: str,
    ai_response: str | None,
    ai_error: str | None,
    horizon_years: int,
) -> str | None:
    smtp_server = os.getenv("SMTP_SERVER", "").strip()
    smtp_port_raw = os.getenv("SMTP_PORT", "587").strip()
    smtp_username = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    email_from = os.getenv("EMAIL_FROM", "").strip() or smtp_username
    from_name = os.getenv("EMAIL_FROM_NAME", "LifeVest").strip() or "LifeVest"
    smtp_use_ssl = smtp_bool(os.getenv("SMTP_USE_SSL"), False)
    smtp_use_tls = smtp_bool(os.getenv("SMTP_USE_TLS"), not smtp_use_ssl)
    email_logo_url = os.getenv("EMAIL_LOGO_URL", "").strip()
    email_logo_path = os.getenv(
        "EMAIL_LOGO_PATH", str(BASE_DIR / "assets" / "img" / "logo.png")
    ).strip()

    if not smtp_server:
        return "SMTP_SERVER is not configured."
    if not email_from:
        return "EMAIL_FROM (or SMTP_USERNAME) is not configured."

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        return "SMTP_PORT is invalid."

    message = EmailMessage()
    message["Subject"] = f"Your LifeVest Future Letter ({horizon_years}-year view)"
    message["From"] = f"{from_name} <{email_from}>"
    message["To"] = recipient_email

    if ai_response:
        clean_response = markdown_to_plain_text(ai_response)
        body = (
            f"Hi {first_name},\n\n"
            "Thanks for submitting your LifeVest form. Here is your AI-generated response:\n\n"
            f"{clean_response}\n\n"
            "Regards,\n"
            "LifeVest"
        )
    else:
        body = (
            f"Hi {first_name},\n\n"
            "Thanks for submitting your LifeVest form.\n\n"
            "We could not generate your AI response at this time."
            f"{' Details: ' + ai_error if ai_error else ''}\n\n"
            "Regards,\n"
            "LifeVest"
        )
    message.set_content(body)

    clean_response_for_html = markdown_to_plain_text(ai_response or "")
    escaped_response_html = escape(clean_response_for_html).replace("\n", "<br>")
    logo_cid = "lifevest-logo"
    logo_html = ""
    logo_bytes = None
    logo_subtype = "png"

    # EMAIL_LOGO_URL supports either:
    # 1) public http(s) URL, or
    # 2) local path (absolute/relative) which we embed inline via CID.
    if email_logo_url and email_logo_url.lower().startswith(("http://", "https://")):
        logo_html = (
            f'<img src="{escape(email_logo_url)}" alt="LifeVest" '
            'style="height:48px; margin-top:8px;" />'
        )
    else:
        if email_logo_url:
            candidate_logo_file = Path(email_logo_url)
            if not candidate_logo_file.is_absolute():
                candidate_logo_file = BASE_DIR / candidate_logo_file
            logo_file = candidate_logo_file
        else:
            logo_file = Path(email_logo_path)
            if not logo_file.is_absolute():
                logo_file = BASE_DIR / logo_file

        if logo_file.exists():
            logo_bytes = logo_file.read_bytes()
            logo_subtype = logo_file.suffix.lower().lstrip(".") or "png"
            logo_html = (
                f'<img src="cid:{logo_cid}" alt="LifeVest" '
                'style="height:48px; margin-top:8px;" />'
            )

    if ai_response:
        html_main = (
            "<p>Thanks for submitting your LifeVest form. "
            "Here is your AI-generated response:</p>"
            f"<div style=\"line-height:1.55; white-space:normal;\">{escaped_response_html}</div>"
        )
    else:
        details_line = f"<p>{escape(ai_error or 'We could not generate your AI response at this time.')}</p>"
        html_main = (
            "<p>Thanks for submitting your LifeVest form.</p>"
            "<p>We could not generate your AI response at this time.</p>"
            f"{details_line}"
        )

    html_body = (
        "<html><body style=\"font-family:Segoe UI, Arial, sans-serif; color:#111827;\">"
        f"<p>Hi {escape(first_name)},</p>"
        f"{html_main}"
        "<br>"
        "<p style=\"margin:0;\">Regards,<br>LifeVest</p>"
        f"{logo_html}"
        "</body></html>"
    )
    message.add_alternative(html_body, subtype="html")
    if logo_bytes:
        html_part = message.get_payload()[-1]
        html_part.add_related(
            logo_bytes,
            maintype="image",
            subtype=logo_subtype,
            cid=f"<{logo_cid}>",
            disposition="inline",
            filename=f"logo.{logo_subtype}",
        )

    try:
        if smtp_use_ssl:
            with smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=20) as server:
                if smtp_username and smtp_password:
                    server.login(smtp_username, smtp_password)
                server.send_message(message)
            return None

        with smtplib.SMTP(smtp_server, smtp_port, timeout=20) as server:
            server.ehlo()
            if smtp_use_tls:
                server.starttls()
                server.ehlo()
            if smtp_username and smtp_password:
                server.login(smtp_username, smtp_password)
            server.send_message(message)
        return None
    except Exception as exc:
        return str(exc)


def build_gemini_prompt(
    entry: dict, dependents_summary: str, product_context: str
) -> str:
    current_date = datetime.now().date()
    current_year = current_date.year
    horizon_years = int(entry["horizon_years"])
    target_year = current_year + horizon_years
    target_age = int(entry["age"]) + horizon_years
    vision_text = entry["success_vision"] or "Not provided"
    context_block = (
        product_context
        if product_context
        else "No product context provided in lifevest.md yet."
    )

    return f"""You are writing a deeply personal future letter and practical analysis.

Write a response with these sections and exact headings:
1) Future Letter
2) Why This Matters
3) How LifeVest Helps
4) Recommended Action Plan for {entry['first_name']}.

Requirements:
- Write directly to {entry['first_name']}.
- Use a warm, grounded tone. No hype, no cliches.
- Reference their life stage and responsibilities.
- Address the specific worry they shared.
- In Recommended Action Plan, include clear and practical next steps.
- Keep total length between 250 and 450 words.
- Timeline accuracy is mandatory:
  - Today's date is {current_date.isoformat()}.
  - Current year is {current_year}.
  - Selected horizon is EXACTLY {horizon_years} years.
  - The letter viewpoint year is {target_year}.
  - Expected age in that year is about {target_age}.
  - Do not mention a different horizon (for example, do not call this a 20-year letter when horizon is 10).
  - If you reference a long-term vision beyond this horizon, label it clearly as a longer-term aspiration.

Form data:
- Email: {entry.get('email', 'Not provided')}
- Name: {entry['first_name']}
- Age: {entry['age']}
- Role: {entry['role']}
- Dependents: {dependents_summary}
- Worry: {entry['current_weight']}
- Time horizon: {horizon_years} years
- Long-term vision from form: {vision_text}

Product context (LifeVest):
{context_block}

Instruction:
- Keep the response aligned with LifeVest's voice and positioning.
- Only use claims that are supported by the product context above.
"""


def extract_text_from_candidates(response: Any) -> str:
    text_parts: list[str] = []
    candidates = getattr(response, "candidates", None) or []

    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None)
            if isinstance(part_text, str) and part_text.strip():
                text_parts.append(part_text.strip())

    return "\n\n".join(text_parts).strip()


def call_gemini(entry: dict, dependents_summary: str) -> tuple[str | None, str | None]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        return None, "GEMINI_API_KEY is not set."

    product_context = load_product_context()
    prompt = build_gemini_prompt(entry, dependents_summary, product_context)

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model=model_name, contents=prompt)
        text = extract_text_from_candidates(response)
        if not text:
            return None, "Gemini returned an empty response."
        return text, None
    except ImportError:
        pass
    except Exception as exc:
        return None, f"Gemini request failed: {exc}"

    try:
        import google.generativeai as genai_legacy

        genai_legacy.configure(api_key=api_key)
        model = genai_legacy.GenerativeModel(model_name)
        response = model.generate_content(prompt)
        text = (getattr(response, "text", "") or "").strip()
        if not text:
            return None, "Gemini returned an empty response."
        return text, None
    except ImportError:
        return None, "Gemini SDK not installed. Install `google-genai` or `google-generativeai`."
    except Exception as exc:
        return None, f"Gemini request failed: {exc}"


def validate_payload(form_data) -> tuple[str | None, dict]:
    email = form_data.get("email", "").strip()
    first_name = form_data.get("first_name", "").strip()
    role = form_data.get("role", "").strip()
    current_weight = form_data.get("current_weight", "").strip()
    success_vision = form_data.get("success_vision", "").strip()
    age_raw = form_data.get("age", "").strip()
    horizon_raw = form_data.get("horizon_years", "10").strip()

    selected_dependents = form_data.getlist("dependents")
    kids_count = form_data.get("kids_count", "").strip()
    partner_name = form_data.get("partner_name", "").strip()

    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return "Please enter a valid email address.", {}
    if not first_name:
        return "First name is required.", {}
    if not age_raw.isdigit():
        return "Age must be a valid number.", {}
    age = int(age_raw)
    if age < 1 or age > 120:
        return "Age must be between 1 and 120.", {}
    if not role:
        return "Role is required.", {}
    if not current_weight:
        return "Please share one thing weighing on you right now.", {}
    if horizon_raw not in {"10", "20"}:
        return "Horizon must be 10 or 20 years.", {}

    dependents_payload = normalize_dependents(selected_dependents, kids_count, partner_name)
    if dependents_payload["kids"] and dependents_payload["kids_count"] < 1:
        return "If you selected kids, include how many.", {}

    payload = {
        "email": email,
        "first_name": first_name,
        "age": age,
        "role": role,
        "dependents_json": json.dumps(dependents_payload),
        "current_weight": current_weight,
        "horizon_years": int(horizon_raw),
        "success_vision": success_vision or None,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    return None, payload


@app.route("/", methods=["GET"])
def home():
    error = session.pop("form_error", None)
    data = session.pop("form_data", {})
    return render_template(
        "index.html", error=error, data=data, is_admin=is_admin_authenticated()
    )


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "GET":
        return render_template_string(ADMIN_LOGIN_HTML, error=None)

    expected_password = os.getenv("ADMIN_PASSWORD", "").strip()
    posted_password = request.form.get("password", "").strip()

    if not expected_password:
        return render_template_string(
            ADMIN_LOGIN_HTML,
            error="ADMIN_PASSWORD is not configured on the server.",
        ), 500

    if posted_password != expected_password:
        return render_template_string(
            ADMIN_LOGIN_HTML,
            error="Invalid admin password.",
        ), 401

    session["is_admin"] = True
    next_url = session.pop("admin_next", None)
    return redirect(next_url or url_for("entries"))


@app.route("/admin/logout", methods=["GET"])
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("home"))


@app.route("/submit", methods=["GET", "POST"])
def submit():
    if request.method == "GET":
        return redirect(url_for("home"))

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    error, payload = validate_payload(request.form)
    if error:
        if is_ajax:
            return jsonify({"ok": False, "error": error}), 400

        sticky_data = {
            "email": request.form.get("email", ""),
            "first_name": request.form.get("first_name", ""),
            "age": request.form.get("age", ""),
            "role": request.form.get("role", ""),
            "dependents": request.form.getlist("dependents"),
            "kids_count": request.form.get("kids_count", ""),
            "partner_name": request.form.get("partner_name", ""),
            "current_weight": request.form.get("current_weight", ""),
            "horizon_years": request.form.get("horizon_years", "10"),
            "success_vision": request.form.get("success_vision", ""),
        }
        session["form_error"] = error
        session["form_data"] = sticky_data
        return redirect(url_for("home"))

    # 1) Save submission first, regardless of AI/email outcome.
    conn = get_db_connection()
    cursor = conn.execute(
        """
        INSERT INTO form_entries (
            email, first_name, age, role, dependents_json,
            current_weight, horizon_years, success_vision,
            ai_response, ai_error, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload["email"],
            payload["first_name"],
            payload["age"],
            payload["role"],
            payload["dependents_json"],
            payload["current_weight"],
            payload["horizon_years"],
            payload["success_vision"],
            None,
            None,
            payload["created_at"],
        ),
    )
    entry_id = cursor.lastrowid
    conn.commit()
    conn.close()

    # 2) Generate AI + send email after the row is already saved.
    dependents_dict = json.loads(payload["dependents_json"])
    dependents_summary = summarize_dependents(dependents_dict)
    ai_response, ai_error = call_gemini(payload, dependents_summary)
    email_error = send_ai_response_email(
        recipient_email=payload["email"],
        first_name=payload["first_name"],
        ai_response=ai_response,
        ai_error=ai_error,
        horizon_years=payload["horizon_years"],
    )
    if email_error:
        ai_error = (
            f"{ai_error} | Email send failed: {email_error}"
            if ai_error
            else f"Email send failed: {email_error}"
        )

    # 3) Update saved row with AI/email results.
    conn = get_db_connection()
    conn.execute(
        "UPDATE form_entries SET ai_response = ?, ai_error = ? WHERE id = ?",
        (ai_response, ai_error, entry_id),
    )
    conn.commit()
    conn.close()

    if is_ajax:
        entries_url = url_for("entries") if is_admin_authenticated() else None
        return jsonify(
            {
                "ok": True,
                "entry_id": entry_id,
                "first_name": payload["first_name"],
                "entries_url": entries_url,
                "email_sent": email_error is None,
            }
        )

    return redirect(url_for("thank_you", entry_id=entry_id))


@app.route("/entries", methods=["GET"])
@admin_required
def entries():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM form_entries ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()

    formatted_rows = []
    for row in rows:
        dep = json.loads(row["dependents_json"])
        formatted_rows.append(
            {
                "id": row["id"],
                "email": row["email"] or "",
                "first_name": row["first_name"],
                "age": row["age"],
                "role": row["role"],
                "horizon_years": row["horizon_years"],
                "created_at": row["created_at"],
                "current_weight": row["current_weight"],
                "success_vision": row["success_vision"],
                "dependents_summary": summarize_dependents(dep),
                "ai_response": row["ai_response"],
                "ai_error": row["ai_error"],
            }
        )

    return render_template_string(ENTRIES_HTML, rows=formatted_rows)


@app.route("/thank-you/<int:entry_id>", methods=["GET"])
def thank_you(entry_id: int):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT first_name FROM form_entries WHERE id = ?",
        (entry_id,),
    ).fetchone()
    conn.close()

    first_name = row["first_name"] if row else "there"
    return render_template_string(THANK_YOU_HTML, first_name=first_name)


@app.route("/reanalyze/<int:entry_id>", methods=["POST"])
@admin_required
def reanalyze(entry_id: int):
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM form_entries WHERE id = ?",
        (entry_id,),
    ).fetchone()
    if not row:
        conn.close()
        return redirect(url_for("entries"))

    entry = {
        "first_name": row["first_name"],
        "email": row["email"] or "",
        "age": row["age"],
        "role": row["role"],
        "current_weight": row["current_weight"],
        "horizon_years": row["horizon_years"],
        "success_vision": row["success_vision"],
    }
    dependents_summary = summarize_dependents(json.loads(row["dependents_json"]))
    ai_response, ai_error = call_gemini(entry, dependents_summary)
    conn.execute(
        "UPDATE form_entries SET ai_response = ?, ai_error = ? WHERE id = ?",
        (ai_response, ai_error, entry_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("entries"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
