import logging
import os
import json
import asyncio
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy import select, func, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user, get_current_user_optional
from app.core.config import settings
from app.core.subscription_guard import check_quota
from app.models.knowledge import KnowledgeEntry
from app.services.vector_service import get_vector_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., description="搜索关键词")
    course_name: Optional[str] = Field(default=None, description="课程名称")
    chapter: Optional[str] = Field(default=None, description="章节")
    content_type: Optional[str] = Field(default=None, description="内容类型: theory/exercise/exam")
    n_results: int = Field(default=5, ge=1, le=20, description="返回结果数量")


class KnowledgeUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None)
    content: Optional[str] = Field(default=None)
    section: Optional[str] = Field(default=None)
    keywords: Optional[str] = Field(default=None)
    difficulty: Optional[int] = Field(default=None, ge=1, le=5)


@router.get("/courses")
async def list_courses(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(
            KnowledgeEntry.course_name,
            func.count(KnowledgeEntry.id).label("entry_count"),
        )
        .where(KnowledgeEntry.is_active == True)
        .group_by(KnowledgeEntry.course_name)
    )
    courses = [
        {"course_name": row.course_name, "entry_count": row.entry_count}
        for row in result.all()
    ]
    return {"courses": courses}


@router.get("/chapters/{course_name}")
async def list_chapters(
    course_name: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(
            KnowledgeEntry.chapter,
            func.count(KnowledgeEntry.id).label("entry_count"),
        )
        .where(KnowledgeEntry.course_name == course_name)
        .where(KnowledgeEntry.is_active == True)
        .group_by(KnowledgeEntry.chapter)
        .order_by(KnowledgeEntry.chapter)
    )
    chapters = [
        {"chapter": row.chapter, "entry_count": row.entry_count}
        for row in result.all()
    ]
    return {"course_name": course_name, "chapters": chapters}


@router.get("/sections/{course_name}/{chapter}")
async def list_sections(
    course_name: str,
    chapter: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(
            KnowledgeEntry.section,
            func.count(KnowledgeEntry.id).label("entry_count"),
        )
        .where(KnowledgeEntry.course_name == course_name)
        .where(KnowledgeEntry.chapter == chapter)
        .where(KnowledgeEntry.is_active == True)
        .where(KnowledgeEntry.section != "")
        .group_by(KnowledgeEntry.section)
        .order_by(KnowledgeEntry.section)
    )
    sections = [
        {"section": row.section, "entry_count": row.entry_count}
        for row in result.all()
    ]
    return {"course_name": course_name, "chapter": chapter, "sections": sections}


@router.get("/entries")
async def list_entries(
    course_name: Optional[str] = Query(default=None),
    chapter: Optional[str] = Query(default=None),
    content_type: Optional[str] = Query(default=None),
    difficulty: Optional[int] = Query(default=None, ge=1, le=5),
    keyword: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(KnowledgeEntry).where(KnowledgeEntry.is_active == True)

    if course_name:
        query = query.where(KnowledgeEntry.course_name == course_name)
    if chapter:
        query = query.where(KnowledgeEntry.chapter == chapter)
    if content_type:
        query = query.where(KnowledgeEntry.content_type == content_type)
    if difficulty:
        query = query.where(KnowledgeEntry.difficulty == difficulty)
    if keyword:
        query = query.where(KnowledgeEntry.content.contains(keyword))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.order_by(KnowledgeEntry.chapter, KnowledgeEntry.page_number)
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    entries = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "entries": [e.to_search_dict() for e in entries],
    }


@router.get("/entry/{entry_id}")
async def get_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(KnowledgeEntry).where(KnowledgeEntry.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="知识条目未找到")

    return entry.to_dict()


@router.post("/search")
async def search_knowledge(
    request: KnowledgeSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    vs = get_vector_service()
    vector_results = await vs.search(
        query=request.query,
        course_name=request.course_name,
        chapter=request.chapter,
        content_type=request.content_type,
        n_results=request.n_results,
    )

    if vector_results:
        return {
            "query": request.query,
            "total": len(vector_results),
            "results": vector_results,
        }

    keyword_query = select(KnowledgeEntry).where(
        KnowledgeEntry.is_active == True,
        KnowledgeEntry.content.contains(request.query),
    )

    if request.course_name:
        keyword_query = keyword_query.where(KnowledgeEntry.course_name == request.course_name)
    if request.chapter:
        keyword_query = keyword_query.where(KnowledgeEntry.chapter == request.chapter)
    if request.content_type:
        keyword_query = keyword_query.where(KnowledgeEntry.content_type == request.content_type)

    keyword_query = keyword_query.limit(request.n_results)
    result = await db.execute(keyword_query)
    entries = result.scalars().all()

    return {
        "query": request.query,
        "total": len(entries),
        "results": [
            {
                "content": e.content[:2000],
                "metadata": {
                    "course_name": e.course_name,
                    "chapter": e.chapter,
                    "section": e.section,
                    "content_type": e.content_type,
                    "difficulty": str(e.difficulty),
                },
                "relevance": 1.0,
                "entry_id": e.id,
            }
            for e in entries
        ],
    }


@router.put("/entry/{entry_id}")
async def update_entry(
    entry_id: int,
    request: KnowledgeUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.get("role") not in ["teacher", "admin"]:
        raise HTTPException(status_code=403, detail="权限不足，只有教师或管理员可以编辑知识库")

    result = await db.execute(
        select(KnowledgeEntry).where(KnowledgeEntry.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="知识条目未找到")

    if request.title is not None:
        entry.title = request.title
    if request.content is not None:
        entry.content = request.content
    if request.section is not None:
        entry.section = request.section
    if request.keywords is not None:
        entry.keywords = request.keywords
    if request.difficulty is not None:
        entry.difficulty = request.difficulty

    await db.commit()
    await db.refresh(entry)

    return {
        "success": True,
        "message": "知识条目已更新",
        "entry": entry.to_dict(),
    }


@router.delete("/entry/{entry_id}")
async def delete_entry(
    entry_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.get("role") not in ["teacher", "admin"]:
        raise HTTPException(status_code=403, detail="权限不足，只有教师或管理员可以删除知识条目")

    result = await db.execute(
        select(KnowledgeEntry).where(KnowledgeEntry.id == entry_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="知识条目未找到")

    entry.is_active = False
    await db.commit()

    return {"success": True, "message": "知识条目已删除"}


@router.get("/stats")
async def knowledge_stats(
    db: AsyncSession = Depends(get_db),
):
    total_result = await db.execute(
        select(func.count(KnowledgeEntry.id)).where(KnowledgeEntry.is_active == True)
    )
    total = total_result.scalar() or 0

    by_type_result = await db.execute(
        select(
            KnowledgeEntry.content_type,
            func.count(KnowledgeEntry.id),
        )
        .where(KnowledgeEntry.is_active == True)
        .group_by(KnowledgeEntry.content_type)
    )
    by_type = {row[0]: row[1] for row in by_type_result.all()}

    by_course_result = await db.execute(
        select(
            KnowledgeEntry.course_name,
            func.count(KnowledgeEntry.id),
        )
        .where(KnowledgeEntry.is_active == True)
        .group_by(KnowledgeEntry.course_name)
    )
    by_course = {row[0]: row[1] for row in by_course_result.all()}

    return {
        "total_entries": total,
        "by_type": by_type,
        "by_course": by_course,
    }


def _parse_uploaded_file(content: bytes, filename: str) -> List[Dict[str, Any]]:
    ext = os.path.splitext(filename)[1].lower()
    text = ""

    if ext in (".txt", ".md"):
        text = content.decode("utf-8", errors="ignore")
    elif ext == ".json":
        data = json.loads(content.decode("utf-8", errors="ignore"))
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            return [data]
    elif ext == ".csv":
        import csv
        import io
        reader = csv.DictReader(io.StringIO(content.decode("utf-8", errors="ignore")))
        return [row for row in reader]
    elif ext == ".pdf":
        try:
            import fitz
            doc = fitz.open(stream=content, filetype="pdf")
            for page in doc:
                text += page.get_text() + "\n"
            doc.close()
        except ImportError:
            raise HTTPException(status_code=400, detail="PDF 解析需要安装 PyMuPDF (pip install pymupdf)")
    elif ext == ".docx":
        try:
            import docx
            import io
            doc = docx.Document(io.BytesIO(content))
            for para in doc.paragraphs:
                text += para.text + "\n"
        except ImportError:
            raise HTTPException(status_code=400, detail="DOCX 解析需要安装 python-docx (pip install python-docx)")
    else:
        raise HTTPException(status_code=400, detail=f"不支持的文件格式: {ext}")

    if text:
        return _chunk_text(text, filename)
    return []


def _chunk_text(text: str, filename: str, chunk_size: int = 800, overlap: int = 100) -> List[Dict[str, Any]]:
    chunks = []
    lines = text.split("\n")
    current_chunk = ""
    chunk_index = 0

    for line in lines:
        if len(current_chunk) + len(line) > chunk_size and current_chunk:
            chunks.append({
                "content": current_chunk.strip(),
                "title": f"{os.path.splitext(filename)[0]} - 片段 {chunk_index + 1}",
                "section": "",
                "content_type": "theory",
                "difficulty": 3,
            })
            chunk_index += 1
            overlap_lines = current_chunk.split("\n")[-3:] if overlap > 0 else []
            current_chunk = "\n".join(overlap_lines) + "\n" + line + "\n"
        else:
            current_chunk += line + "\n"

    if current_chunk.strip():
        chunks.append({
            "content": current_chunk.strip(),
            "title": f"{os.path.splitext(filename)[0]} - 片段 {chunk_index + 1}",
            "section": "",
            "content_type": "theory",
            "difficulty": 3,
        })

    return chunks


@router.post("/upload")
async def upload_knowledge(
    file: UploadFile = File(...),
    course_name: str = Form(...),
    chapter: str = Form(default="综合"),
    source: str = Form(default=""),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件格式，允许: {', '.join(settings.ALLOWED_UPLOAD_EXTENSIONS)}")

    # 知识库数量配额检查
    quota_result = await check_quota(int(current_user["student_id"]), "knowledge_base_upload")
    if not quota_result["allowed"]:
        raise HTTPException(
            status_code=429,
            detail=f"知识库数量已达上限（{quota_result['limit']}个），请升级到专业版获取更多知识库",
        )

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"文件大小超过限制 ({settings.MAX_UPLOAD_SIZE_MB}MB)")

    try:
        parsed_items = _parse_uploaded_file(content, file.filename or "upload")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文件解析失败: {str(e)}")

    if not parsed_items:
        raise HTTPException(status_code=400, detail="文件内容为空或无法解析")

    created_entries = []
    vector_entries = []

    for item in parsed_items:
        entry = KnowledgeEntry(
            course_name=course_name,
            chapter=item.get("chapter", chapter),
            section=item.get("section", ""),
            title=item.get("title", ""),
            content=item.get("content", ""),
            content_type=item.get("content_type", "theory"),
            keywords=item.get("keywords", ""),
            difficulty=item.get("difficulty", 3),
            source=source or file.filename or "",
        )
        db.add(entry)
        created_entries.append(entry)

        vector_entries.append({
            "course_name": course_name,
            "chapter": item.get("chapter", chapter),
            "section": item.get("section", ""),
            "content": item.get("content", ""),
            "content_type": item.get("content_type", "theory"),
            "difficulty": item.get("difficulty", 3),
        })

    await db.commit()
    for entry in created_entries:
        await db.refresh(entry)

    vs = get_vector_service()
    asyncio.create_task(vs.index_knowledge_entries(vector_entries))

    return {
        "success": True,
        "message": f"成功导入 {len(created_entries)} 条知识条目",
        "imported_count": len(created_entries),
        "course_name": course_name,
    }


@router.get("/courses/list")
async def get_courses_list(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(
            KnowledgeEntry.course_name,
            func.count(KnowledgeEntry.id).label("entry_count"),
        )
        .where(KnowledgeEntry.is_active == True)
        .group_by(KnowledgeEntry.course_name)
    )
    courses = [row.course_name for row in result.all()]
    return {"courses": courses}
