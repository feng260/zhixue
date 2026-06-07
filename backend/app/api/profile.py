import json
from typing import Dict, Any, Optional, List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.student import StudentProfile
from app.services.behavior_service import update_profile_from_behavior
from app.agents.profile_agent import ProfileAgent

router = APIRouter(prefix="/api/profile", tags=["profile"])


class ProfileCreateRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    name: str = Field(default="", description="学生姓名")
    course_name: str = Field(default="", description="课程名称")


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, description="学生姓名")
    cognitive_style: Optional[str] = Field(default=None, description="认知风格")
    learning_pace: Optional[str] = Field(default=None, description="学习速度")
    strengths: Optional[list] = Field(default=None, description="优势知识点")
    weaknesses: Optional[list] = Field(default=None, description="薄弱知识点")
    preferred_resources: Optional[list] = Field(default=None, description="偏好资源类型")
    knowledge_level: Optional[Dict[str, int]] = Field(default=None, description="各知识点掌握程度")
    interests: Optional[list] = Field(default=None, description="学习兴趣")
    goals: Optional[list] = Field(default=None, description="学习目标")
    notes: Optional[str] = Field(default=None, description="备注")
    courses_enrolled: Optional[list] = Field(default=None, description="注册课程")
    total_interactions: Optional[int] = Field(default=None, description="总交互次数")


_REQUEST_TO_MODEL_FIELD_MAP = {
    "preferred_resources": "preferred_resource_types",
    "knowledge_level": "knowledge_base_level",
    "goals": "learning_goals",
    "courses_enrolled": "target_courses",
    "total_interactions": "interaction_count",
}


_COGNITIVE_STYLE_CN = {
    "visual": "视觉型", "auditory": "听觉型", "reading": "阅读型", "kinesthetic": "动觉型", "mixed": "混合型",
}
_LEARNING_PACE_CN = {
    "slow": "慢速", "moderate": "适中", "fast": "快速", "intensive": "高强度",
}
_RESOURCE_TYPE_CN = {
    "doc": "文档", "exercise": "练习", "mindmap": "思维导图", "reading": "阅读材料",
    "video": "视频", "code": "代码示例", "ppt": "课件",
}
_KB_LEVEL_CN = {
    "beginner": "入门", "elementary": "入门", "introductory": "入门",
    "intermediate": "中等", "moderate": "中等", "medium": "中等",
    "advanced": "进阶", "proficient": "精通", "expert": "精通",
}
_GOAL_CN = {
    "exam_preparation": "备考", "improve_grades": "提升成绩", "practical_skills": "实践技能",
    "career_development": "职业发展", "interest_learning": "兴趣学习", "research": "学术研究",
    "certification": "考证", "job_interview": "求职面试",
}
_COURSE_CN = {
    "Operating Systems": "操作系统", "Software Engineering": "软件工程",
    "Data Structures": "数据结构", "Algorithms": "算法",
    "Database Systems": "数据库系统", "Computer Networks": "计算机网络",
    "Object-Oriented Programming": "面向对象程序设计",
    "Software Project Practice": "软件项目实践",
    "Computer Organization": "计算机组成原理", "Compiler Principles": "编译原理",
    "Artificial Intelligence": "人工智能", "Machine Learning": "机器学习",
    "Discrete Mathematics": "离散数学", "Linear Algebra": "线性代数",
    "Probability and Statistics": "概率论与数理统计", "Calculus": "微积分",
    "operating_systems": "操作系统", "software_engineering": "软件工程",
    "data_structures": "数据结构", "algorithms": "算法",
    "database_systems": "数据库系统", "computer_networks": "计算机网络",
    "object_oriented_programming": "面向对象程序设计",
    "software_project_practice": "软件项目实践",
    "process_management": "进程管理", "process_scheduling": "进程调度",
    "tree_data_structures": "树结构", "linked_lists": "链表",
    "binary_trees": "二叉树", "sorting_algorithms": "排序算法",
    "project_practice": "项目实践",
}
_META_KEYS = {"level", "known_concepts", "weak_concepts", "error_prone_areas", "completeness", "asked_dimensions"}


def _translate_kb(kb: Any) -> Dict[str, Any]:
    if not isinstance(kb, dict):
        return {}
    result = {}
    for k, v in kb.items():
        if k in _META_KEYS:
            continue
        cn_key = _COURSE_CN.get(k, k)
        if isinstance(v, str):
            cn_val = _KB_LEVEL_CN.get(v, v)
            result[cn_key] = cn_val
        elif isinstance(v, dict):
            level_val = v.get("level", "中等")
            if isinstance(level_val, str):
                level_val = _KB_LEVEL_CN.get(level_val, level_val)
            result[cn_key] = {**v, "level": level_val}
        else:
            result[cn_key] = v
    return result


def _translate_list(items: list, mapping: Dict[str, str]) -> list:
    return [mapping.get(str(item), str(item)) for item in items]


def _profile_to_dict(profile: StudentProfile) -> Dict[str, Any]:
    cognitive_style_raw = profile.cognitive_style or "visual"
    learning_pace_raw = profile.learning_pace or "moderate"
    preferred_resources_raw = profile.preferred_resource_types or []
    goals_raw = profile.learning_goals or []
    courses_raw = profile.target_courses or []
    kb_raw = profile.knowledge_base_level or {}

    cognitive_style_cn = _COGNITIVE_STYLE_CN.get(cognitive_style_raw, cognitive_style_raw)
    learning_pace_cn = _LEARNING_PACE_CN.get(learning_pace_raw, learning_pace_raw)
    preferred_resources_cn = _translate_list(preferred_resources_raw, _RESOURCE_TYPE_CN)
    goals_cn = _translate_list(goals_raw, _GOAL_CN)
    courses_cn = _translate_list(courses_raw, _COURSE_CN)
    kb_cn = _translate_kb(kb_raw)

    return {
        "student_id": profile.student_id,
        "name": profile.name or "",
        "major": profile.major or "",
        "grade_level": profile.grade_level or "",
        "cognitive_style": cognitive_style_raw,
        "cognitive_style_cn": cognitive_style_cn,
        "learning_pace": learning_pace_raw,
        "learning_pace_cn": learning_pace_cn,
        "strengths": profile.strengths or [],
        "weaknesses": profile.weaknesses or [],
        "preferred_resources": preferred_resources_cn,
        "preferred_resource_types": preferred_resources_raw,
        "knowledge_level": kb_cn,
        "knowledge_base": kb_raw,
        "interests": profile.interests or [],
        "goals": goals_cn,
        "learning_goals": goals_raw,
        "notes": profile.notes or "",
        "courses_enrolled": courses_cn,
        "target_courses": courses_raw,
        "error_prone_areas": profile.error_prone_areas or [],
        "learning_time_per_week": str(profile.weekly_study_hours) if profile.weekly_study_hours else "",
        "asked_dimensions": profile.asked_dimensions or [],
        "created_at": profile.created_at.isoformat() if profile.created_at else "",
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else "",
        "total_interactions": profile.interaction_count or 0,
        "total_resources_generated": profile.total_resources_generated or 0,
    }


def _get_default_profile(student_id: str) -> Dict[str, Any]:
    profile = StudentProfile(student_id=student_id)
    return _profile_to_dict(profile)


async def _get_or_create_profile(student_id: str, db: AsyncSession) -> StudentProfile:
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        profile = StudentProfile(student_id=student_id)
        db.add(profile)
        await db.flush()
        await db.commit()
    return profile


@router.get("/{student_id}")
async def get_profile(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return {"student_id": student_id, "profile": _get_default_profile(student_id)}
    return {"student_id": student_id, "profile": _profile_to_dict(profile)}


@router.post("/create")
async def create_profile(
    request: ProfileCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == request.student_id)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="学生画像已存在")

    profile = StudentProfile(student_id=request.student_id)
    if request.name:
        profile.name = request.name
    if request.course_name:
        profile.target_courses = [request.course_name]

    db.add(profile)
    await db.flush()
    await db.commit()

    return {
        "student_id": request.student_id,
        "profile": _profile_to_dict(profile),
        "message": "学生画像创建成功",
    }


@router.put("/{student_id}")
async def update_profile(
    student_id: str,
    request: ProfileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    profile = await _get_or_create_profile(student_id, db)

    update_data = request.model_dump(exclude_none=True)
    for api_field, value in update_data.items():
        model_field = _REQUEST_TO_MODEL_FIELD_MAP.get(api_field, api_field)
        setattr(profile, model_field, value)

    await db.flush()
    await db.commit()
    await db.refresh(profile)

    return {
        "student_id": student_id,
        "profile": _profile_to_dict(profile),
        "message": "学生画像更新成功",
    }


@router.get("/{student_id}/summary")
async def get_profile_summary(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return {
            "student_id": student_id,
            "summary": f"学生{student_id}尚未建立画像。",
            "raw_profile": _get_default_profile(student_id),
        }

    profile_dict = _profile_to_dict(profile)

    cognitive_style_map = {
        "visual": "视觉型学习者",
        "auditory": "听觉型学习者",
        "reading": "阅读型学习者",
        "kinesthetic": "实践型学习者",
    }
    pace_map = {
        "slow": "稳健型",
        "moderate": "标准型",
        "fast": "快速型",
    }

    cognitive_label = cognitive_style_map.get(profile_dict.get("cognitive_style", "visual"), "视觉型学习者")
    pace_label = pace_map.get(profile_dict.get("learning_pace", "moderate"), "标准型")

    strengths = profile_dict.get("strengths", [])
    weaknesses = profile_dict.get("weaknesses", [])

    summary = (
        f"{profile_dict.get('name', '学生')}是一名{cognitive_label}，学习节奏属于{pace_label}。"
    )

    if strengths:
        summary += f"\n擅长领域：{'、'.join(strengths)}。"
    if weaknesses:
        summary += f"\n需要提升的领域：{'、'.join(weaknesses)}。"

    courses = profile_dict.get("courses_enrolled", [])
    if courses:
        summary += f"\n已注册课程：{'、'.join(courses)}。"
    else:
        summary += "\n尚未注册具体课程。"

    return {
        "student_id": student_id,
        "summary": summary,
        "raw_profile": profile_dict,
    }


@router.get("/{student_id}/visualization")
async def get_profile_visualization(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return {
            "student_id": student_id,
            "radar_chart": {"labels": [], "datasets": []},
            "bar_chart": {"labels": [], "datasets": []},
            "summary": {
                "total_knowledge_points": 0,
                "average_mastery": 0,
                "strongest": "",
                "weakest": "",
            },
        }

    profile_dict = _profile_to_dict(profile)

    COGNITIVE_STYLE_CN = {"visual": "视觉型", "auditory": "听觉型", "reading": "阅读型", "kinesthetic": "动觉型"}
    LEARNING_PACE_CN = {"slow": "慢速", "moderate": "适中", "fast": "快速"}
    RESOURCE_TYPE_CN = {"doc": "文档", "exercise": "练习", "mindmap": "思维导图", "reading": "阅读", "video": "视频", "code": "代码", "ppt": "课件"}
    LEVEL_MAP = {"入门": 25, "中等": 50, "进阶": 75, "精通": 100}
    _META_KEYS = {"level", "known_concepts", "weak_concepts", "error_prone_areas", "completeness", "asked_dimensions"}

    radar_labels = ["知识基础", "学习能力", "学习投入", "目标清晰度", "资源匹配"]
    radar_values = [50.0, 50.0, 50.0, 50.0, 50.0]

    kb = profile_dict.get("knowledge_base", profile_dict.get("knowledge_level", {}))
    if isinstance(kb, dict):
        if "level" in kb:
            level_val = kb.get("level", "中等")
            radar_values[0] = float(LEVEL_MAP.get(level_val, 50))
        else:
            filtered = {k: v for k, v in kb.items() if k not in _META_KEYS}
            if filtered:
                vals = [float(v) if isinstance(v, (int, float)) else float(LEVEL_MAP.get(str(v), 50)) for v in filtered.values()]
                radar_values[0] = sum(vals) / len(vals) if vals else 50.0

    cognitive = profile_dict.get("cognitive_style", "")
    radar_values[1] = 75.0 if cognitive and cognitive in COGNITIVE_STYLE_CN else 30.0

    time_str = str(profile_dict.get("learning_time_per_week", ""))
    if "10" in time_str or "多" in time_str:
        radar_values[2] = 90.0
    elif any(x in time_str for x in ["5", "6", "7", "8"]):
        radar_values[2] = 70.0
    elif any(x in time_str for x in ["3", "4"]):
        radar_values[2] = 50.0
    elif any(x in time_str for x in ["1", "2", "少"]):
        radar_values[2] = 30.0
    else:
        radar_values[2] = 40.0

    goals = profile_dict.get("goals", profile_dict.get("learning_goals", []))
    radar_values[3] = min(float(len(goals) * 25), 100.0) if goals else 20.0

    resources = profile_dict.get("preferred_resources", profile_dict.get("preferred_resource_types", []))
    radar_values[4] = min(float(len(resources) / 7 * 100), 100.0) if resources else 30.0

    radar_data = {
        "labels": radar_labels,
        "datasets": [{"label": "学习画像", "data": radar_values}],
    }

    course_labels = []
    course_values = []
    courses = profile_dict.get("courses_enrolled", profile_dict.get("target_courses", []))
    if courses and isinstance(courses, list):
        for course in courses[:6]:
            if isinstance(kb, dict) and course in kb:
                v = kb[course]
                course_labels.append(course)
                course_values.append(float(v) if isinstance(v, (int, float)) else float(LEVEL_MAP.get(str(v), 50)))
            else:
                course_labels.append(course)
                course_values.append(50.0)

    bar_data = {
        "labels": course_labels,
        "datasets": [{"label": "掌握程度", "data": course_values}],
    }

    strongest = ""
    weakest = ""
    if course_labels and course_values:
        max_idx = course_values.index(max(course_values))
        min_idx = course_values.index(min(course_values))
        strongest = course_labels[max_idx]
        weakest = course_labels[min_idx]

    avg_mastery = sum(radar_values) / len(radar_values) if radar_values else 0

    return {
        "student_id": student_id,
        "radar_chart": radar_data,
        "bar_chart": bar_data,
        "summary": {
            "total_knowledge_points": len(course_labels),
            "average_mastery": round(avg_mastery, 1),
            "strongest": strongest,
            "weakest": weakest,
        },
    }


@router.post("/{student_id}/sync-behavior")
async def sync_profile_from_behavior(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """根据学习行为数据同步更新学生画像"""
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    profile = await _get_or_create_profile(student_id, db)
    profile_dict = _profile_to_dict(profile)

    updated_dict = update_profile_from_behavior(student_id, profile_dict, db)

    # 将更新后的字段写回数据库模型
    profile.interaction_count = updated_dict["total_interactions"]

    knowledge_level = updated_dict.get("knowledge_level")
    if knowledge_level is not None:
        profile.knowledge_base_level = knowledge_level

    await db.flush()
    await db.commit()
    await db.refresh(profile)

    result = _profile_to_dict(profile)
    # 附带行为统计信息
    behavior_stats = updated_dict.get("_behavior_stats")
    if behavior_stats:
        result["behavior_stats"] = behavior_stats

    return {
        "student_id": student_id,
        "profile": result,
        "message": "学习行为数据同步成功",
    }


# ─── 引导式画像问答 ──────────────────────────────────────────────────────────────

_profile_agent: Optional[ProfileAgent] = None


def _get_profile_agent() -> ProfileAgent:
    global _profile_agent
    if _profile_agent is None:
        _profile_agent = ProfileAgent()
    return _profile_agent


class GuidedAnswerRequest(BaseModel):
    answer: str = Field(..., max_length=2000, description="学生对当前问题的回答")
    current_dimension: str = Field(default="", description="当前正在回答的维度")


@router.get("/{student_id}/guided-questions")
async def get_guided_questions(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """获取AI主动提出的画像构建问题"""
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    profile = await _get_or_create_profile(student_id, db)
    profile_dict = _profile_to_dict(profile)

    agent = _get_profile_agent()
    result = agent.generate_profile_questions(profile_dict)

    questions = result.get("questions", [])
    introduction = result.get("introduction", "让我来了解一下你的学习情况吧！")

    # 计算画像完整度
    completeness = _calculate_profile_completeness(profile_dict)

    return {
        "student_id": student_id,
        "introduction": introduction,
        "questions": questions,
        "completeness": completeness,
        "profile": profile_dict,
    }


@router.post("/{student_id}/guided-answer")
async def submit_guided_answer(
    student_id: str,
    request: GuidedAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """提交引导式问答的回答，更新画像并返回下一个问题"""
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    profile = await _get_or_create_profile(student_id, db)
    profile_dict = _profile_to_dict(profile)

    agent = _get_profile_agent()
    result = agent.update_profile_with_question(
        profile_dict, request.answer, request.current_dimension
    )

    updated_profile = result["updated_profile"]
    _apply_profile_update(profile, updated_profile)
    await db.flush()
    await db.commit()
    await db.refresh(profile)

    new_profile_dict = _profile_to_dict(profile)
    completeness = _calculate_profile_completeness(new_profile_dict)

    next_question = result.get("next_question")
    response_msg = result.get("response_text", "收到！")

    if next_question:
        response_msg += f"\n\n{next_question.get('question', '')}"
        if next_question.get("options"):
            options_text = "、".join([f"「{o}」" for o in next_question["options"]])
            response_msg += f"\n可以选择：{options_text}，也可以自由回答。"

    next_questions = [next_question] if next_question else []

    return {
        "student_id": student_id,
        "response": response_msg,
        "profile_updated": True,
        "completeness": completeness,
        "next_questions": next_questions,
        "profile": new_profile_dict,
    }


@router.post("/{student_id}/reset")
async def reset_profile(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="画像不存在")
    reset_fields = {
        "knowledge_base_level": {},
        "cognitive_style": "",
        "learning_pace": "",
        "strengths": [],
        "weaknesses": [],
        "preferred_resource_types": [],
        "target_courses": [],
        "learning_goals": [],
        "error_prone_areas": [],
        "asked_dimensions": [],
        "weekly_study_hours": 0.0,
        "interaction_count": 0,
        "total_resources_generated": 0,
    }
    for field, value in reset_fields.items():
        setattr(profile, field, value)
    await db.flush()
    await db.commit()
    await db.refresh(profile)
    return {
        "student_id": student_id,
        "message": "画像已重置，可以重新构建",
        "profile": _profile_to_dict(profile),
    }


def _apply_profile_update(profile: StudentProfile, updated: Dict[str, Any]) -> None:
    """将更新后的画像字典写回数据库模型"""
    field_map = {
        "name": "name",
        "cognitive_style": "cognitive_style",
        "learning_pace": "learning_pace",
        "strengths": "strengths",
        "weaknesses": "weaknesses",
        "interests": "interests",
        "notes": "notes",
        "knowledge_base": "knowledge_base_level",
        "knowledge_level": "knowledge_base_level",
        "preferred_resource_types": "preferred_resource_types",
        "preferred_resources": "preferred_resource_types",
        "learning_goals": "learning_goals",
        "goals": "learning_goals",
        "target_courses": "target_courses",
        "courses_enrolled": "target_courses",
        "error_prone_areas": "error_prone_areas",
        "major": "major",
        "grade_level": "grade_level",
        "learning_time_per_week": "weekly_study_hours",
        "interaction_count": "interaction_count",
        "total_interactions": "interaction_count",
        "asked_dimensions": "asked_dimensions",
    }
    for api_key, model_key in field_map.items():
        val = updated.get(api_key)
        if val is not None and hasattr(profile, model_key):
            # weekly_study_hours 是 Float，需转换字符串
            if model_key == "weekly_study_hours" and isinstance(val, str):
                import re
                nums = re.findall(r'\d+', val)
                if nums:
                    val = float(nums[0])
                else:
                    val = 0.0
            # knowledge_base_level 是 JSON dict，需确保不是字符串
            if model_key == "knowledge_base_level" and isinstance(val, str):
                try:
                    val = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    val = {}
            setattr(profile, model_key, val)


def _calculate_profile_completeness(profile: Dict[str, Any]) -> float:
    """计算画像完整度"""
    dimensions = [
        ("name", lambda v: bool(v and str(v).strip())),
        ("cognitive_style", lambda v: bool(v and str(v).strip())),
        ("learning_pace", lambda v: bool(v and str(v).strip())),
        ("strengths", lambda v: bool(v and len(v) > 0)),
        ("weaknesses", lambda v: bool(v and len(v) > 0)),
        ("courses_enrolled", lambda v: bool(v and len(v) > 0)),
        ("goals", lambda v: bool(v and len(v) > 0)),
        ("knowledge_level", lambda v: bool(v and len(v) > 0)),
        ("interests", lambda v: bool(v and len(v) > 0)),
        ("preferred_resources", lambda v: bool(v and len(v) > 0)),
    ]
    filled = sum(1 for key, check in dimensions if check(profile.get(key)))
    return round(filled / len(dimensions), 2)
