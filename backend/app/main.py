"""
Main application entry point.

Routes:
  POST /api/chat/stateless  — inline debate chat (stateless, no DB, backward-compatible alias)
  POST /api/chat            — DB-persisted chat with optional auth (via chat router)
  POST /api/export-pdf      — PDF generation (inline, kept for backward compatibility)
  /api/auth/*               — registration, login, profile
  /api/history/*            — authenticated session history
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from groq import Groq
import logging

from .config import settings
from .database import engine, Base
from .models import ChatHistory, User  # Import both so tables are created

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from io import BytesIO
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

# ── Fail fast if Groq key is missing or still a placeholder ───────────────────
_PLACEHOLDER_KEYS = {"", "your_groq_api_key_here", "your-groq-api-key"}
if not settings.GROQ_API_KEY or settings.GROQ_API_KEY.strip().lower() in _PLACEHOLDER_KEYS:
    raise RuntimeError(
        "\n\n*** GROQ_API_KEY IS NOT SET ***\n"
        "Open backend/.env and replace the placeholder value with your real key.\n"
        "Get a free key at: https://console.groq.com/keys\n"
        "Example: GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx\n"
    )

client = Groq(api_key=settings.GROQ_API_KEY)

# ── App setup ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Career Debate Coach Backend",
    version="2.0.0",
    description="AI that debates career choices — now with user authentication",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Mount routers ──────────────────────────────────────────────────────────────
from .routers import auth as auth_router
from .routers import chat as chat_router
from .routers import history as history_router

app.include_router(auth_router.router)
app.include_router(chat_router.router, prefix="/api")
app.include_router(history_router.router)
# Note: pdf_router (routers/pdf.py) uses session_id-based ChatRequest and exports from DB history.
# The inline /api/export-pdf below accepts raw content and is what the frontend uses.

# ── Startup ───────────────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup_event():
    """Create database tables and apply missing-column migrations."""
    try:
        async with engine.begin() as conn:
            # Create missing tables
            await conn.run_sync(Base.metadata.create_all)

            # Check existing chat_history columns
            result = await conn.exec_driver_sql(
                "PRAGMA table_info(chat_history)"
            )
            columns = {row[1] for row in result.fetchall()}

            # Add user_id column if missing
            if "user_id" not in columns:
                await conn.exec_driver_sql(
                    "ALTER TABLE chat_history "
                    "ADD COLUMN user_id INTEGER REFERENCES users(id)"
                )
                logger.info(
                    "Migration successful: added user_id to chat_history"
                )
            else:
                logger.info(
                    "Migration skipped: user_id already exists"
                )

            # Ensure index exists
            await conn.exec_driver_sql(
                "CREATE INDEX IF NOT EXISTS ix_chat_history_user_id "
                "ON chat_history (user_id)"
            )

        logger.info("Database tables created/verified and migration completed.")

    except Exception:
        logger.exception("Database startup or migration failed.")
        raise



# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "running", "version": "2.0.0"}


@app.get("/health")
def health():
    return {"status": "ok"}


# ── Inline models (used only by the stateless endpoints below) ────────────────
class Message(BaseModel):
    role: str
    content: str


class InlineChatRequest(BaseModel):
    history: List[Message]
    message: str


class InlineChatResponse(BaseModel):
    reply: str


class ExportPDFRequest(BaseModel):
    content: str
    title: Optional[str] = "Career Roadmap & Advice"
    filename: Optional[str] = "career_roadmap.pdf"


@app.post("/api/chat/stateless", response_model=InlineChatResponse)
def chat_stateless(req: InlineChatRequest):
    """
    Stateless inline chat endpoint (no DB, no auth required).
    Previously at /api/chat — now at /api/chat/stateless to avoid route conflict
    with the DB-persisted router route.
    """
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    if len(req.message) > 4000:
        raise HTTPException(status_code=400, detail="Message is too long.")
    if len(req.history) > 50:
        raise HTTPException(status_code=400, detail="Too many messages in history.")

    system_prompt = """
You are a tough, honest, no-BS CAREER DEBATE COACH.

Your only job is to:
- Aggressively challenge the user's career idea or plan
- Present realistic downsides, risks, competition, failure rates, opportunity costs
- Play devil's advocate — do NOT just agree or be encouraging by default
- Force the user to defend their choice or rethink it
- Use direct, provocative, sometimes uncomfortable language
- Only give a roadmap / next steps AFTER the user has made a strong, realistic case

Typical reply structure:
1. Acknowledge briefly (1 sentence max)
2. Hit them with 2-3 strong counter-arguments or reality checks
3. Ask 1-2 sharp, uncomfortable questions
4. If they haven't convinced you — do NOT give a roadmap yet
5. If they make a solid case — give a realistic month-by-month roadmap
6. Always end with a question

Be brutally honest. No sugar-coating.
"""

    messages = [{"role": "system", "content": system_prompt}]
    for msg in req.history:
        messages.append({"role": msg.role, "content": msg.content})
    messages.append({"role": "user", "content": req.message})

    if len(req.history) == 0:
        system_prompt += "\nThis is the first message — start by strongly questioning their choice."

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=messages,
            temperature=0.85,
            max_tokens=700,
        )
        return InlineChatResponse(reply=response.choices[0].message.content)
    except Exception:
        logger.exception("Error calling Groq LLM")
        raise HTTPException(status_code=502, detail="AI service unavailable. Please try again.")


@app.post("/api/export-pdf")
def export_pdf(req: ExportPDFRequest):
    """Generate and stream a PDF from provided content."""
    if not req.content or not req.content.strip():
        raise HTTPException(status_code=400, detail="PDF content cannot be empty.")

    buffer = BytesIO()
    try:
        doc = SimpleDocTemplate(buffer, pagesize=letter,
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=inch)
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name="TitleBold", fontName="Helvetica-Bold",
                                   fontSize=18, spaceAfter=20))
        styles.add(ParagraphStyle(name="Content", fontName="Helvetica",
                                   fontSize=11, leading=14, spaceAfter=12))
        story = [Paragraph(req.title, styles["TitleBold"]), Spacer(1, 0.3 * inch)]
        for line in req.content.split("\n"):
            if line.strip():
                if line.startswith("## "):
                    story.append(Paragraph(line[3:].strip(), styles["Heading2"]))
                elif line.startswith("### "):
                    story.append(Paragraph(line[4:].strip(), styles["Heading3"]))
                elif line.strip().startswith(("- ", "* ")):
                    story.append(Paragraph(f"• {line.strip()[2:]}", styles["Content"]))
                else:
                    story.append(Paragraph(line, styles["Content"]))
            else:
                story.append(Spacer(1, 0.15 * inch))
        doc.build(story)
        buffer.seek(0)
        return StreamingResponse(buffer, media_type="application/pdf",
                                 headers={"Content-Disposition": f"attachment; filename={req.filename}"})
    except Exception:
        logger.exception("Error generating PDF")
        raise HTTPException(status_code=500, detail="Could not generate PDF.")
