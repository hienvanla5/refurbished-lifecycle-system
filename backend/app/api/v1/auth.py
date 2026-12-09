from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.schemas import (
    ApiResponse,
    AuthenticatedUserPayload,
    LoginRequest,
    LoginTokenPayload,
    success_response,
)
from app.services import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])


@router.post(
    "/login",
    response_model=ApiResponse[LoginTokenPayload],
    status_code=status.HTTP_200_OK,
    summary="Đăng nhập và cấp JWT Access Token",
)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[LoginTokenPayload]:
    """Xác thực tài khoản qua bcrypt và trả về JWT cùng thông tin vai trò."""
    token_data = AuthService.authenticate(
        session=db,
        username=payload.username,
        password=payload.password,
        client_platform=payload.client_platform,
    )
    return success_response(
        data=token_data,
        message="Đăng nhập thành công",
    )


@router.get(
    "/me",
    response_model=ApiResponse[AuthenticatedUserPayload],
    status_code=status.HTTP_200_OK,
    summary="Lấy thông tin tài khoản hiện hành",
)
def read_current_user(
    current_user: CurrentUser,
) -> ApiResponse[AuthenticatedUserPayload]:
    """Trả về thông tin tài khoản đang đăng nhập kèm vai trò RBAC và cờ Quản trị gốc."""
    return success_response(
        data=AuthService.serialize_user(current_user),
        message="Lấy thông tin tài khoản thành công",
    )
