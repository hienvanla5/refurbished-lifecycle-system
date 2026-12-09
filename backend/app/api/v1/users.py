from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    UserCreateRequest,
    UserItemPayload,
    UserListPayload,
    UserUpdateRequest,
    success_response,
)
from app.services import UserService

router = APIRouter(prefix="/users", tags=["Users Management (FR-14)"])

_CREATE_USER_OPENAPI_EXAMPLES = {
    "create_salesperson": {
        "summary": "1. Tạo tài khoản Nhân viên kinh doanh mới",
        "value": {
            "username": "sales_linh",
            "full_name": "Nguyễn Thùy Linh",
            "password": "Sales@2026",
            "role": "SALESPERSON",
            "is_active": True,
        },
    },
    "create_technician": {
        "summary": "2. Tạo tài khoản Kỹ thuật viên mới",
        "value": {
            "username": "tech_huy",
            "full_name": "Trần Quốc Huy",
            "password": "Tech@2026",
            "role": "TECHNICIAN",
            "is_active": True,
        },
    },
}

_UPDATE_USER_OPENAPI_EXAMPLES = {
    "deactivate_user": {
        "summary": "1. Khóa quyền truy cập tài khoản nhân sự",
        "value": {"is_active": False},
    },
    "change_role_and_name": {
        "summary": "2. Cập nhật họ tên & chuyển vai trò nhân sự",
        "value": {"full_name": "Nguyễn Thùy Linh (Trưởng ca)", "role": "ADMIN"},
    },
    "reset_password": {
        "summary": "3. Đặt lại mật khẩu mới cho nhân sự",
        "value": {"new_password": "NewPass@2026"},
    },
}


@router.get(
    "",
    response_model=ApiResponse[UserListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách tài khoản nhân sự (Admin)",
    description=(
        "Truy vấn danh sách tài khoản nhân sự có phân trang kèm thống kê theo trạng thái "
        "hoạt động và vai trò RBAC. Chỉ dành cho vai trò ADMIN."
    ),
)
def list_users(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[
        UserRole | None,
        Query(description="Lọc theo vai trò RBAC (ADMIN, SALESPERSON, TECHNICIAN)"),
    ] = None,
    is_active: Annotated[
        bool | None,
        Query(description="Lọc theo trạng thái hoạt động (true: đang hoạt động, false: đã khóa)"),
    ] = None,
    search: Annotated[
        str | None,
        Query(max_length=100, description="Tìm theo tên đăng nhập hoặc họ tên nhân sự"),
    ] = None,
    page: Annotated[int, Query(ge=1, description="Số trang (bắt đầu từ 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Số bản ghi mỗi trang")] = 20,
) -> ApiResponse[UserListPayload]:
    """Endpoint liệt kê tài khoản nhân sự chỉ dành cho ADMIN."""
    _ = current_user
    payload = UserService.list_users(
        db,
        role=role,
        is_active=is_active,
        search=search,
        page=page,
        page_size=page_size,
    )
    return success_response(
        data=payload,
        message="Lấy danh sách tài khoản nhân sự thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/{user_id}",
    response_model=ApiResponse[UserItemPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Chi tiết một tài khoản nhân sự (Admin)",
    description="Trả về thông tin chi tiết một tài khoản nhân sự theo `user_id` (chỉ ADMIN).",
)
def get_user_detail(
    user_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UserItemPayload]:
    """Endpoint đọc chi tiết tài khoản nhân sự chỉ dành cho ADMIN."""
    _ = current_user
    payload = UserService.get_user_detail(db, user_id=user_id)
    return success_response(
        data=payload,
        message="Lấy thông tin tài khoản nhân sự thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "",
    response_model=ApiResponse[UserItemPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Tạo tài khoản nhân sự mới (Admin)",
    description=(
        "Tạo mới tài khoản nhân sự, băm mật khẩu bằng bcrypt và ghi nhật ký `AuditLog`. "
        "Chặn trùng tên đăng nhập không phân biệt hoa thường (HTTP 409). "
        "Chỉ tài khoản Quản trị gốc (`is_root_admin = true`) mới được tạo thêm tài khoản `ADMIN` "
        "(Quản trị ủy quyền cố tạo `ADMIN` bị chặn HTTP 403)."
    ),
)
def create_user(
    payload: Annotated[
        UserCreateRequest,
        Body(openapi_examples=_CREATE_USER_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UserItemPayload]:
    """Endpoint tạo tài khoản nhân sự mới chỉ dành cho ADMIN."""
    created_payload = UserService.create_user(
        db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=created_payload,
        message="Tạo tài khoản nhân sự thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.patch(
    "/{user_id}",
    response_model=ApiResponse[UserItemPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Cập nhật thông tin, vai trò, khóa/mở khóa hoặc đặt lại mật khẩu (Admin)",
    description=(
        "Cập nhật họ tên, vai trò RBAC, trạng thái `is_active` hoặc đặt lại mật khẩu mới cho "
        "tài khoản nhân sự và ghi `AuditLog`. Áp dụng mô hình 1 Quản trị gốc + Quản trị ủy quyền: "
        "tài khoản Quản trị gốc bất khả xâm phạm (HTTP 403); Quản trị ủy quyền chỉ được quản lý "
        "Kinh doanh/Kỹ thuật viên và tự sửa thông tin bản thân (cố sửa/khóa ADMIN khác hoặc nâng "
        "vai trò lên ADMIN trả HTTP 403). Chặn tự khóa/tự hạ vai trò chính mình (HTTP 409)."
    ),
)
def update_user(
    user_id: str,
    payload: Annotated[
        UserUpdateRequest,
        Body(openapi_examples=_UPDATE_USER_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UserItemPayload]:
    """Endpoint cập nhật/khóa/mở khóa tài khoản nhân sự chỉ dành cho ADMIN."""
    updated_payload = UserService.update_user(
        db,
        user_id=user_id,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=updated_payload,
        message="Cập nhật tài khoản nhân sự thành công",
        code=http_status.HTTP_200_OK,
    )
