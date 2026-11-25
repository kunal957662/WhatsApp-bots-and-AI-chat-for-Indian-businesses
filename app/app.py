
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import (
    create_table,
    add_question,
    get_all_questions,
    update_question_status
)


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

UPLOAD_DIR = PROJECT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

MAX_IMAGE_SIZE = 5 * 1024 * 1024       # 5 MB
MAX_PDF_SIZE = 10 * 1024 * 1024        # 10 MB


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="Vyohm AI Content Engine",
    description="AI Atlas India Question Collection Platform",
    version="1.0.0"
)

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
    UPLOAD_DIR.mkdir(exist_ok=True)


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
        MAX_IMAGE_SIZE if file_type == "image"
        else MAX_PDF_SIZE
    )

    file_content = await upload.read(max_size + 1)

    if len(file_content) > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"{file_type.capitalize()} file is too large."
        )

    # Basic file signature validation
    if file_type == "pdf":
        if not file_content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

    elif file_type == "image":

        valid_signatures = {
            ".jpg": (b"\xff\xd8\xff",),
            ".jpeg": (b"\xff\xd8\xff",),
            ".png": (b"\x89PNG\r\n\x1a\n",),
            ".webp": (b"RIFF",)
        }

        if not any(
            file_content.startswith(signature)
            for signature in valid_signatures[extension]
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid image file."
            )

        if extension == ".webp" and file_content[8:12] != b"WEBP":
            raise HTTPException(
                status_code=400,
                detail="Invalid WebP image."
            )

    # Generate a safe, unique filename
    import uuid

    safe_filename = f"{uuid.uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / safe_filename

    with open(file_path, "wb") as file:
        file.write(file_content)

    return str(file_path.relative_to(PROJECT_DIR))


# ==========================================
# HOME PAGE
# ==========================================

@app.get("/")
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# ==========================================
# QUESTION COLLECTION PAGE
# ==========================================

@app.get("/questions")
async def questions_page(request: Request):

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
async def admin_dashboard(request: Request):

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
    image: UploadFile = File(None),
    bill_pdf: UploadFile = File(None)
):

    question = question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    image_path = None
    bill_pdf_path = None

    try:

        if image and image.filename:
            image_path = await save_upload(
                image,
                "image"
            )

        if bill_pdf and bill_pdf.filename:
            bill_pdf_path = await save_upload(
                bill_pdf,
                "pdf"
            )

        saved_id = add_question(
            question=question,
            category="Uncategorized",
            source="Website Submission",
            image_path=image_path,
            bill_pdf_path=bill_pdf_path,
            source_url=None
        )

        if saved_id is None:

            # Remove newly uploaded files if question already exists
            for relative_path in (image_path, bill_pdf_path):
                if relative_path:
                    file_path = PROJECT_DIR / relative_path
                    if file_path.exists():
                        file_path.unlink()

            raise HTTPException(
                status_code=409,
                detail="This question already exists."
            )

    except Exception:
        # Clean up uploaded files if saving fails
        for relative_path in (image_path, bill_pdf_path):
            if relative_path:
                file_path = PROJECT_DIR / relative_path
                if file_path.exists():
                    file_path.unlink()
        raise

    return {
        "message": "Question submitted successfully.",
        "question_id": saved_id
    }


# ==========================================
# HUMAN EXPERT REVIEW
# ==========================================

@app.post("/questions/{question_id}/review")
async def review_question(
    question_id: int,
    status: str = Form(...)
):

    if status not in ["approved", "rejected"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid review status."
        )

    questions = get_all_questions()

    question_exists = any(
        item["id"] == question_id
        for item in questions
    )

    if not question_exists:
        raise HTTPException(
            status_code=404,
            detail="Question not found."
        )

    update_question_status(
        question_id,
        status
    )

    return {
        "message": f"Question {status} successfully.",
        "question_id": question_id,
        "status": status
    }
