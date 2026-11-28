
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from fastapi import (
    FastAPI,
    Request,
    Form,
    UploadFile,
    File,
    HTTPException
)

from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field

from app.database import (
    create_table,
    add_question,
    get_all_questions,
    update_question_status
)


# ==========================================
# ENVIRONMENT VARIABLES
# ==========================================

load_dotenv()


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

if os.getenv("VERCEL") == "1":
    UPLOAD_DIR = Path("/tmp/uploads")
else:
    UPLOAD_DIR = PROJECT_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_PDF_SIZE = 10 * 1024 * 1024

SITE_URL = "https://whatsapp.aiatlasindia.com"


# ==========================================
# GROQ CONFIGURATION
# ==========================================

GROQ_MODEL = "openai/gpt-oss-20b"


def get_groq_client():

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="AI assistant is temporarily unavailable."
        )

    return Groq(
        api_key=api_key,
        timeout=30.0,
        max_retries=1
    )


# ==========================================
# AI ASSISTANT REQUEST MODEL
# ==========================================

class AssistantChatRequest(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=1500
    )


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="Vyohm AI Content Engine",
    description="AI Atlas India Question Collection Platform",
    version="1.0.0"
)


# ==========================================
# STATIC FILES AND TEMPLATES
# ==========================================

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

@app.on_event("startup")
async def startup_event():

    create_table()

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# ==========================================
# XML SITEMAP
# ==========================================

@app.get("/sitemap.xml", include_in_schema=False)
def sitemap():

    xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>{SITE_URL}/</loc>
    </url>
    <url>
        <loc>{SITE_URL}/questions</loc>
    </url>
</urlset>
"""

    return Response(
        content=xml_content,
        media_type="application/xml"
    )


# ==========================================
# MOVABLE AI ASSISTANT CHAT API
# ==========================================

@app.post("/assistant/chat")
def assistant_chat(payload: AssistantChatRequest):

    user_message = payload.message.strip()

    if not user_message:

        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    try:

        client = get_groq_client()

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": """
You are AI Atlas Assistant for AI Atlas India.

Your main subject areas are:

- WhatsApp Business API
- WhatsApp chatbots
- AI chat assistants
- Business automation
- Customer support automation
- WhatsApp integrations
- Pricing and setup concepts
- AI tools for Indian businesses

RULES:

1. Answer in simple, clear and helpful English.
2. Give practical explanations for Indian businesses.
3. Keep answers concise but useful.
4. Ask clarification questions when necessary.
5. Never invent prices, provider policies or technical facts.
6. If information may have changed, recommend checking
   the relevant provider's official documentation.
7. Never pretend to be a human expert.
8. Never claim an answer has been expert-verified.
9. Never reveal API keys or internal application information.
10. Never request passwords or unnecessary personal information.
11. For unrelated questions, politely explain your main
    area of expertise.
12. Make clear that you are an AI assistant and not an
    official representative of any provider.
"""
                },
                {
                    "role": "user",
                    "content": user_message
                }
            ],
            temperature=0.3,
            max_completion_tokens=800,
            reasoning_effort="low"
        )

        if not response.choices:
            raise ValueError("Empty AI response.")

        reply = response.choices[0].message.content

        if not reply or not reply.strip():
            raise ValueError("AI returned an empty response.")

        return {
            "reply": reply.strip()
        }

    except HTTPException:
        raise

    except Exception as error:

        print("AI Assistant Error:", str(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to generate a response right now. Please try again."
        )


# ==========================================
# UPLOAD FILE CLEANUP
# ==========================================

def delete_uploaded_file(file_path):

    if not file_path:
        return

    path = Path(file_path)

    if not path.is_absolute():
        path = PROJECT_DIR / path

    if path.exists() and path.is_file():
        path.unlink()


# ==========================================
# FILE UPLOAD VALIDATION
# ==========================================

async def save_upload(upload: UploadFile, file_type: str):

    if not upload or not upload.filename:
        return None

    extension = Path(upload.filename).suffix.lower()

    allowed_types = {
        "image": {
            ".jpg": ("image/jpeg",),
            ".jpeg": ("image/jpeg",),
            ".png": ("image/png",),
            ".webp": ("image/webp",)
        },
        "pdf": {
            ".pdf": ("application/pdf",)
        }
    }

    if file_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Unsupported upload type."
        )

    allowed = allowed_types[file_type]

    if extension not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {file_type} file extension."
        )

    if upload.content_type not in allowed[extension]:
        raise HTTPException(
            status_code=400,
            detail="File content type does not match its extension."
        )

    max_size = (
        MAX_IMAGE_SIZE
        if file_type == "image"
        else MAX_PDF_SIZE
    )

    file_content = await upload.read(max_size + 1)

    if len(file_content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    if len(file_content) > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"{file_type.capitalize()} file exceeds the size limit."
        )

    # Validate PDF signature
    if file_type == "pdf":

        if not file_content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

    # Validate image signature
    elif file_type == "image":

        valid_signatures = {
            ".jpg": b"\xff\xd8\xff",
            ".jpeg": b"\xff\xd8\xff",
            ".png": b"\x89PNG\r\n\x1a\n",
            ".webp": b"RIFF"
        }

        if not file_content.startswith(
            valid_signatures[extension]
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid image file."
            )

        if extension == ".webp":

            if file_content[8:12] != b"WEBP":
                raise HTTPException(
                    status_code=400,
                    detail="Invalid WebP image."
                )

    # Save with a randomly generated filename
    safe_filename = f"{uuid.uuid4().hex}{extension}"

    file_path = UPLOAD_DIR / safe_filename

    try:

        with open(file_path, "wb") as file:
            file.write(file_content)

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded file."
        )

    if os.getenv("VERCEL") == "1":
        return str(file_path)

    return str(file_path.relative_to(PROJECT_DIR))


# ==========================================
# HOME PAGE
# ==========================================

@app.get("/")
def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# ==========================================
# QUESTION COLLECTION PAGE
# ==========================================

@app.get("/questions")
def questions_page(request: Request):

    questions = get_all_questions()

    return templates.TemplateResponse(
        request=request,
        name="questions.html",
        context={
            "questions": questions
        }
    )


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.get("/dashboard")
def admin_dashboard(request: Request):

    questions = get_all_questions()

    total_questions = len(questions)

    processed_questions = sum(
        1 for item in questions
        if item.get("ai_processed_at")
    )

    pending_reviews = sum(
        1 for item in questions
        if item.get("ai_processed_at")
        and item.get("status") == "pending"
    )

    approved_questions = sum(
        1 for item in questions
        if item.get("status") == "approved"
    )

    rejected_questions = sum(
        1 for item in questions
        if item.get("status") == "rejected"
    )

    stats = {
        "total": total_questions,
        "processed": processed_questions,
        "pending": pending_reviews,
        "approved": approved_questions,
        "rejected": rejected_questions
    }

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "stats": stats
        }
    )


# ==========================================
# ADD NEW QUESTION
# ==========================================

@app.post("/questions/add")
async def add_new_question(
    question: str = Form(...),
    category: str = Form("Other"),
    source: str = Form("Manual"),
    product_image: UploadFile = File(None),
    bill_pdf: UploadFile = File(None)
):

    question = question.strip()
    category = category.strip() or "Other"
    source = source.strip() or "Manual"

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    if len(question) < 5:
        raise HTTPException(
            status_code=400,
            detail="Question must contain at least 5 characters."
        )

    image_path = None
    bill_pdf_path = None

    try:

        if product_image and product_image.filename:

            image_path = await save_upload(
                product_image,
                "image"
            )

        if bill_pdf and bill_pdf.filename:

            bill_pdf_path = await save_upload(
                bill_pdf,
                "pdf"
            )

        saved_id = add_question(
            question=question,
            category=category,
            source=source,
            image_path=image_path,
            bill_pdf_path=bill_pdf_path,
            source_url=None
        )

        if saved_id is None:

            raise HTTPException(
                status_code=409,
                detail="This question already exists."
            )

    except Exception:

        for uploaded_path in (
            image_path,
            bill_pdf_path
        ):

            try:
                delete_uploaded_file(uploaded_path)

            except OSError:
                pass

        raise

    finally:

        if product_image:
            await product_image.close()

        if bill_pdf:
            await bill_pdf.close()

    return RedirectResponse(
        url="/questions",
        status_code=303
    )


# ==========================================
# HUMAN EXPERT REVIEW
# ==========================================

@app.post("/questions/{question_id}/review")
def review_question(
    question_id: int,
    status: str = Form(...)
):

    if status not in ["approved", "rejected"]:

        raise HTTPException(
            status_code=400,
            detail="Invalid review status."
        )

    updated = update_question_status(
        question_id,
        status
    )

    if not updated:

        raise HTTPException(
            status_code=404,
            detail="Question not found."
        )

    return RedirectResponse(
        url="/questions",
        status_code=303
    )


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "Vyohm AI Content Engine"
    }
