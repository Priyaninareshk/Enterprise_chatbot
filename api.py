import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from services.api_models import AskDetailedResponse, AskRequest, AskSimpleResponse, Citation
from services.cache_service import RedisCacheService
from services.chatbot import load_chatbot
from services.embedder import create_vector_store
from services.mongo_service import departments_collection, documents_collection, users_collection
from services.pdf_loader import load_and_split_pdf

app = FastAPI()
cache = RedisCacheService()
SUPPORTED_DEPARTMENTS = ["HR", "Finance", "IT", "Sales"]
UPLOAD_DIR = Path("uploads")
SESSIONS: dict[str, dict[str, str]] = {}
DEPARTMENTS = set(SUPPORTED_DEPARTMENTS)


def _seed_users():
    try:
        if users_collection.count_documents({}) == 0:
            users_collection.insert_many(
                [
                    {"username": "admin", "password": "admin123", "role": "admin", "department": "ALL"},
                    {"username": "hr_user", "password": "user123", "role": "user", "department": "HR"},
                    {"username": "finance_user", "password": "user123", "role": "user", "department": "Finance"},
                    {"username": "it_user", "password": "user123", "role": "user", "department": "IT"},
                ]
            )
    except Exception:
        # Keep startup resilient even if Mongo is unavailable.
        pass


def _seed_departments():
    try:
        for name in SUPPORTED_DEPARTMENTS:
            departments_collection.update_one({"name": name}, {"$setOnInsert": {"name": name}}, upsert=True)
        names = [item.get("name", "").strip() for item in departments_collection.find({}, {"_id": 0, "name": 1})]
        DEPARTMENTS.update([item for item in names if item])
    except Exception:
        pass


def _extract_citations(source_documents: list[Any]) -> list[dict[str, Any]]:
    citations = []
    for doc in source_documents:
        metadata = getattr(doc, "metadata", {}) or {}
        citations.append(
            {
                "source": metadata.get("source", "unknown"),
                "page": metadata.get("page"),
                "chunk": metadata.get("chunk"),
                "department": metadata.get("department"),
            }
        )
    return citations


def _run_qa(query: str, role: str, include_sources: bool = False) -> dict[str, Any]:
    start = time.perf_counter()
    cache_key = cache.build_key(role=role, query=query, include_sources=include_sources)
    cached = cache.get(cache_key)
    if cached is not None:
        cached["cache_hit"] = True
        return cached

    try:
        qa_bot = load_chatbot(role)
        response = qa_bot.invoke(query)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM/retrieval failed: {exc}") from exc
    answer = response["result"]
    citations = _extract_citations(response.get("source_documents", [])) if include_sources else []
    payload = {
        "answer": answer,
        "citations": citations,
        "role": role,
        "cache_hit": False,
        "latency_ms": int((time.perf_counter() - start) * 1000),
    }
    cache.set(cache_key, payload)
    return payload


def _resolve_effective_role(token: str, requested_role: str | None) -> str:
    session = _require_session(token)
    if session.get("role") == "admin":
        effective = (requested_role or session.get("department", "HR")).strip()
    else:
        effective = session.get("department", "HR")

    if effective not in DEPARTMENTS:
        raise HTTPException(status_code=400, detail=f"Unknown department: {effective}")
    return effective


def _require_session(token: str) -> dict[str, str]:
    session = SESSIONS.get(token)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return session


def _require_admin(token: str) -> dict[str, str]:
    session = _require_session(token)
    if session.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return session


def _rebuild_index_from_uploads() -> dict[str, Any]:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    all_chunks = []

    for pdf in sorted(UPLOAD_DIR.glob("*.pdf")):
        chunks = load_and_split_pdf(pdf)
        department = pdf.stem.split("_")[0]
        for chunk in chunks:
            chunk.metadata["department"] = department
        all_chunks.extend(chunks)

    if not all_chunks:
        raise HTTPException(status_code=400, detail="No PDF chunks found in uploads/")

    create_vector_store(all_chunks)
    return {"indexed_chunks": len(all_chunks)}


def _create_user_record(username: str, password: str, role: str, department: str) -> dict[str, str]:
    normalized_role = role.strip().lower()
    if normalized_role not in {"admin", "user"}:
        raise HTTPException(status_code=400, detail="role must be 'admin' or 'user'")

    clean_username = username.strip()
    clean_password = password.strip()
    clean_department = department.strip()
    if not clean_username or not clean_password:
        raise HTTPException(status_code=400, detail="username and password are required")

    if normalized_role == "admin":
        clean_department = "ALL"
    elif clean_department not in DEPARTMENTS:
        raise HTTPException(
            status_code=400,
            detail=f"department must be one of: {', '.join(sorted(DEPARTMENTS))}",
        )

    if users_collection.find_one({"username": clean_username}):
        raise HTTPException(status_code=409, detail="username already exists")

    users_collection.insert_one(
        {
            "username": clean_username,
            "password": clean_password,
            "role": normalized_role,
            "department": clean_department,
        }
    )
    return {"message": f"User '{clean_username}' created successfully"}


_seed_users()
_seed_departments()


@app.get("/ask")
def ask_question(query: str, role: str, token: str) -> AskSimpleResponse:
    effective_role = _resolve_effective_role(token, role)
    result = _run_qa(query=query, role=effective_role, include_sources=False)
    return AskSimpleResponse(answer=result["answer"])


@app.post("/ask")
def ask_question_post(payload: AskRequest) -> AskSimpleResponse:
    effective_role = _resolve_effective_role(payload.token, payload.role)
    result = _run_qa(query=payload.query, role=effective_role, include_sources=False)
    return AskSimpleResponse(answer=result["answer"])


@app.get("/ask/detailed")
def ask_question_detailed(query: str, role: str, token: str) -> AskDetailedResponse:
    effective_role = _resolve_effective_role(token, role)
    result = _run_qa(query=query, role=effective_role, include_sources=True)
    citations = [Citation(**item) for item in result["citations"]]
    return AskDetailedResponse(
        answer=result["answer"],
        citations=citations,
        role=result["role"],
        cache_hit=result["cache_hit"],
        latency_ms=result["latency_ms"],
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "cache_available": cache.available}


@app.get("/departments")
def departments() -> dict[str, list[str]]:
    return {"departments": sorted(DEPARTMENTS)}


@app.post("/auth/login")
def auth_login(username: str = Form(...), password: str = Form(...)) -> dict[str, Any]:
    user = users_collection.find_one({"username": username, "password": password}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = str(uuid.uuid4())
    SESSIONS[token] = {
        "username": user["username"],
        "role": user["role"],
        "department": user.get("department", "HR"),
    }
    return {"token": token, **SESSIONS[token]}


@app.post("/auth/register")
def auth_register(
    username: str = Form(...),
    password: str = Form(...),
    department: str = Form(...),
    role: str = Form("user"),
) -> dict[str, str]:
    return _create_user_record(username=username, password=password, role=role, department=department)


@app.post("/auth/logout")
def auth_logout(token: str = Form(...)) -> dict[str, str]:
    SESSIONS.pop(token, None)
    return {"message": "Logged out"}


@app.get("/auth/me")
def auth_me(token: str) -> dict[str, str]:
    return _require_session(token)


@app.get("/admin/dashboard")
def admin_dashboard(token: str) -> dict[str, Any]:
    _require_admin(token)
    pdf_files = list(UPLOAD_DIR.glob("*.pdf")) if UPLOAD_DIR.exists() else []
    return {
        "documents_count": len(pdf_files),
        "cache_available": cache.available,
        "departments": sorted(DEPARTMENTS),
        "users_count": users_collection.count_documents({}),
    }


@app.post("/admin/upload")
def admin_upload_document(
    token: str = Form(...),
    department: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    session = _require_admin(token)

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{department}_{Path(file.filename).name}"
    destination = UPLOAD_DIR / safe_name

    with destination.open("wb") as handle:
        shutil.copyfileobj(file.file, handle)

    documents_collection.insert_one(
        {
            "filename": safe_name,
            "department": department,
            "uploaded_by": session["username"],
            "uploaded_at": int(time.time()),
        }
    )
    return {"message": "Uploaded successfully", "filename": safe_name}


@app.post("/upload/")
def upload_document_compat(
    token: str = Form(...),
    department: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    return admin_upload_document(token=token, department=department, file=file)


@app.get("/admin/documents")
def admin_list_documents(token: str) -> dict[str, Any]:
    _require_admin(token)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    docs = []
    for pdf in sorted(UPLOAD_DIR.glob("*.pdf")):
        docs.append({"name": pdf.name, "size_bytes": pdf.stat().st_size})
    return {"documents": docs}


@app.delete("/admin/documents/{filename}")
def admin_delete_document(filename: str, token: str) -> dict[str, str]:
    _require_admin(token)
    target = (UPLOAD_DIR / filename).resolve()
    base = UPLOAD_DIR.resolve()
    if not str(target).startswith(str(base)):
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not target.exists():
        raise HTTPException(status_code=404, detail="File not found")

    target.unlink()
    documents_collection.delete_many({"filename": filename})
    return {"message": "Deleted successfully"}


@app.post("/admin/reindex")
def admin_reindex(token: str) -> dict[str, Any]:
    _require_admin(token)
    index_info = _rebuild_index_from_uploads()
    return {"message": "Reindex completed", **index_info}


@app.post("/create/")
def create_department(token: str = Form(...), department: str = Form(...)) -> dict[str, Any]:
    _require_admin(token)
    name = department.strip()
    if not name:
        raise HTTPException(status_code=400, detail="department is required")
    DEPARTMENTS.add(name)
    try:
        departments_collection.update_one({"name": name}, {"$setOnInsert": {"name": name}}, upsert=True)
    except Exception:
        pass
    return {"message": "Department created", "department": name, "departments": sorted(DEPARTMENTS)}


@app.get("/admin/users")
def admin_users(token: str) -> dict[str, Any]:
    _require_admin(token)
    users = list(users_collection.find({}, {"_id": 0, "username": 1, "role": 1, "department": 1}))
    return {"users": users}


@app.post("/admin/users")
def admin_create_user(
    token: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    department: str = Form(...),
) -> dict[str, str]:
    _require_admin(token)
    return _create_user_record(username=username, password=password, role=role, department=department)


@app.post("/ask/")
def ask_question_compat(
    token: str = Form(...),
    query: str = Form(...),
    role: str | None = Form(None),
) -> dict[str, Any]:
    effective_role = _resolve_effective_role(token, role)
    result = _run_qa(query=query, role=effective_role, include_sources=True)
    return {
        "answer": result["answer"],
        "citations": result["citations"],
        "role": result["role"],
        "cache_hit": result["cache_hit"],
        "latency_ms": result["latency_ms"],
    }
