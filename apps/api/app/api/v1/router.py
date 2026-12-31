"""Version 1 API router aggregating public auth, platform auth, governance, and system."""

from fastapi import APIRouter

from app.api.v1.attachments import router as attachments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.parent import router as parent_router
from app.api.v1.phase7c_ai_studio import (
    school_phase7c_router,
    student_phase7c_router,
    teacher_phase7c_router,
)
from app.api.v1.platform.audit_logs import router as platform_audit_logs_router
from app.api.v1.platform.auth import router as platform_auth_router
from app.api.v1.platform.schools import router as platform_schools_router
from app.api.v1.school import router as school_router
from app.api.v1.school_academic import router as school_academic_router
from app.api.v1.school_academics import router as school_academics_router
from app.api.v1.school_attendance import router as school_attendance_router
from app.api.v1.school_directory import router as school_directory_router
from app.api.v1.school_homework_doubts import router as school_homework_doubts_router
from app.api.v1.school_syllabus import router as school_syllabus_router
from app.api.v1.school_trust_ops import router as school_trust_ops_router
from app.api.v1.student import router as student_router
from app.api.v1.teacher import router as teacher_router
from app.api.v1.teacher_academics import router as teacher_academics_router
from app.api.v1.teacher_homework_doubts import router as teacher_homework_doubts_router
from app.api.v1.teacher_syllabus import router as teacher_syllabus_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(attachments_router)
api_v1_router.include_router(school_router)
api_v1_router.include_router(school_directory_router)
api_v1_router.include_router(school_academic_router)
api_v1_router.include_router(school_academics_router)
api_v1_router.include_router(school_attendance_router)
api_v1_router.include_router(school_syllabus_router)
api_v1_router.include_router(school_homework_doubts_router)
api_v1_router.include_router(school_trust_ops_router)
api_v1_router.include_router(school_phase7c_router)
api_v1_router.include_router(teacher_router)
api_v1_router.include_router(teacher_academics_router)
api_v1_router.include_router(teacher_syllabus_router)
api_v1_router.include_router(teacher_homework_doubts_router)
api_v1_router.include_router(teacher_phase7c_router)
api_v1_router.include_router(parent_router)
api_v1_router.include_router(student_router)
api_v1_router.include_router(student_phase7c_router)
api_v1_router.include_router(platform_auth_router)
api_v1_router.include_router(platform_schools_router)
api_v1_router.include_router(platform_audit_logs_router)
