from fastapi import APIRouter, status

from app.api.v1 import (
    ai,
    audit_logs,
    auth,
    criteria,
    dashboard,
    device_models,
    devices,
    health,
    inspections,
    notifications,
    parts,
    public,
    sales,
    users,
    warranties,
)
from app.schemas.common import ErrorResponse

STANDARD_ERROR_RESPONSES = {
    status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Yêu cầu không hợp lệ"},
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse, "description": "Chưa xác thực"},
    status.HTTP_403_FORBIDDEN: {"model": ErrorResponse, "description": "Không đủ quyền RBAC"},
    status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Không tìm thấy dữ liệu"},
    status.HTTP_409_CONFLICT: {"model": ErrorResponse, "description": "Xung đột nghiệp vụ"},
    status.HTTP_422_UNPROCESSABLE_CONTENT: {
        "model": ErrorResponse,
        "description": "Lỗi validation Pydantic",
    },
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ErrorResponse,
        "description": "Dịch vụ tạm gián đoạn",
    },
}

api_router = APIRouter(responses=STANDARD_ERROR_RESPONSES)
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(dashboard.router)
api_router.include_router(audit_logs.router)
api_router.include_router(notifications.router)
api_router.include_router(devices.router)
api_router.include_router(device_models.router)
api_router.include_router(criteria.router)
api_router.include_router(inspections.router)
api_router.include_router(ai.router)
api_router.include_router(parts.router)
api_router.include_router(sales.router)
api_router.include_router(warranties.router)
api_router.include_router(public.router)
