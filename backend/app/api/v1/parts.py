from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    PartCompatibilityAssignPayload,
    PartCompatibilityAssignRequest,
    PartCompatibilityDeletePayload,
    PartCompatibilityListPayload,
    SparePartCreateRequest,
    SparePartItemPayload,
    SparePartListPayload,
    SparePartUpdateRequest,
    success_response,
)
from app.services import PartService

router = APIRouter(prefix="/parts", tags=["Spare Parts & Compatibility (FR-06)"])

_CREATE_PART_OPENAPI_EXAMPLES = {
    "standard_part": {
        "summary": "1. Tạo linh kiện mới kèm gán dòng máy tương thích",
        "value": {
            "part_code": "BAT-IP14P-OEM-02",
            "part_name": "Pin iPhone 14 Pro Dung lượng cao (3200mAh)",
            "category": "PIN",
            "unit_price": "1180000.00",
            "stock_quantity": 8,
            "min_stock_threshold": 5,
            "compatibilities": [
                {
                    "model_id": "mdl-apple-ip14pro-256",
                    "technical_note": "Kiểm tra cell >= 3.85V và sang cổ cáp BMS.",
                }
            ],
        },
    },
    "low_stock_part": {
        "summary": "2. Tạo linh kiện ở mức cảnh báo tồn thấp (stock <= threshold)",
        "value": {
            "part_code": "CAM-IP15PM-SUB-01",
            "part_name": "Cụm Camera Sau iPhone 15 Pro Max (5x Telephoto)",
            "category": "CAMERA",
            "unit_price": "3850000.00",
            "stock_quantity": 2,
            "min_stock_threshold": 4,
        },
    },
}

_UPDATE_PART_OPENAPI_EXAMPLES = {
    "restock_delta": {
        "summary": "1. Nhập thêm +10 chiếc vào tồn kho (stock_delta)",
        "value": {"stock_delta": 10},
    },
    "adjust_price_and_threshold": {
        "summary": "2. Cập nhật đơn giá & ngưỡng cảnh báo tồn tối thiểu",
        "value": {"unit_price": "1290000.00", "min_stock_threshold": 6},
    },
}

_COMPATIBILITY_OPENAPI_EXAMPLES = {
    "single_model": {
        "summary": "1. Gán 1 dòng máy tương thích",
        "value": {
            "model_id": "mdl-apple-ip14pro-256",
            "technical_note": "Khuyến nghị thay kèm ron chống nước mới.",
        },
    },
    "batch_models": {
        "summary": "2. Gán hàng loạt nhiều dòng máy tương thích",
        "value": {
            "items": [
                {
                    "model_id": "mdl-apple-ip14pro-256",
                    "technical_note": "Đo dòng sạc 5V/2A ổn định sau lắp.",
                },
                {
                    "model_id": "mdl-apple-ip15pm-256",
                    "technical_note": "Kiểm tra chuẩn USB-C PD 27W.",
                },
            ]
        },
    },
}


@router.get(
    "",
    response_model=ApiResponse[SparePartListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách linh kiện kho, lọc dòng máy tương thích & cảnh báo tồn thấp",
    description=(
        "Truy vấn danh sách linh kiện trong bảng `spare_parts` có phân trang; hỗ trợ lọc "
        "linh kiện tương thích theo `model_id` (tận dụng chỉ mục `idx_part_compat_model` cho "
        "Android Picker & AI), lọc theo `category`, từ khóa `part_code`/`part_name` và cảnh "
        "báo tồn kho thấp (`stock_quantity <= min_stock_threshold`)."
    ),
)
def list_parts(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    model_id: Annotated[
        str | None,
        Query(max_length=36, description="Lọc các linh kiện tương thích với dòng máy `model_id`"),
    ] = None,
    category: Annotated[
        str | None,
        Query(
            max_length=50,
            description=(
                "Lọc theo nhóm linh kiện "
                "(VD: PIN, MAN_HINH, CAMERA, IC_BO_MACH, CONG_SAC, AM_THANH)"
            ),
        ),
    ] = None,
    low_stock_only: Annotated[
        bool,
        Query(description="Chỉ hiển thị linh kiện có stock_quantity <= min_stock_threshold"),
    ] = False,
    out_of_stock_only: Annotated[
        bool,
        Query(description="Chỉ hiển thị linh kiện đã hết hàng (stock_quantity == 0)"),
    ] = False,
    in_stock_only: Annotated[
        bool,
        Query(description="Chỉ hiển thị linh kiện còn hàng trong kho (stock_quantity > 0)"),
    ] = False,
    search: Annotated[
        str | None,
        Query(max_length=100, description="Tìm theo mã linh kiện (part_code) hoặc tên (part_name)"),
    ] = None,
    page: Annotated[int, Query(ge=1, description="Số trang (bắt đầu từ 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Số bản ghi mỗi trang")] = 20,
) -> ApiResponse[SparePartListPayload]:
    """Endpoint đọc danh sách linh kiện dành cho ADMIN và TECHNICIAN."""
    _ = current_user
    payload = PartService.list_parts(
        db,
        model_id=model_id,
        category=category,
        low_stock_only=low_stock_only,
        out_of_stock_only=out_of_stock_only,
        in_stock_only=in_stock_only,
        search=search,
        page=page,
        page_size=page_size,
    )
    return success_response(
        data=payload,
        message="Lấy danh sách linh kiện kho thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/{part_id}",
    response_model=ApiResponse[SparePartItemPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Chi tiết linh kiện, trạng thái tồn kho & danh sách dòng máy tương thích",
    description=(
        "Trả về thông tin chi tiết một linh kiện theo `part_id`, "
        "cảnh báo tồn thấp và tương thích."
    ),
)
def get_part_detail(
    part_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SparePartItemPayload]:
    """Endpoint xem chi tiết linh kiện dành cho ADMIN và TECHNICIAN."""
    _ = current_user
    payload = PartService.get_part_detail(db, part_id=part_id)
    return success_response(
        data=payload,
        message="Lấy chi tiết linh kiện thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "",
    response_model=ApiResponse[SparePartItemPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Tạo mới linh kiện trong kho (Admin)",
    description=(
        "Tạo linh kiện mới trong `spare_parts`; kiểm tra trùng `part_code` (HTTP 409) và "
        "ràng buộc `unit_price >= 0`, `stock_quantity >= 0` (HTTP 422). Hỗ trợ gán kèm "
        "danh sách dòng máy tương thích nếu truyền `compatibilities`."
    ),
)
def create_part(
    payload: Annotated[
        SparePartCreateRequest,
        Body(openapi_examples=_CREATE_PART_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SparePartItemPayload]:
    """Endpoint tạo linh kiện mới chỉ dành cho ADMIN."""
    created_payload = PartService.create_part(
        db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=created_payload,
        message="Tạo linh kiện mới trong kho thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.patch(
    "/{part_id}",
    response_model=ApiResponse[SparePartItemPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Cập nhật thông tin, đơn giá hoặc tồn kho linh kiện (Admin)",
    description=(
        "Cập nhật tên, nhóm, mã `part_code`, `unit_price`, `min_stock_threshold` hoặc tồn kho "
        "qua `stock_quantity` / `stock_delta` bằng khóa hàng `SELECT ... FOR UPDATE`."
    ),
)
def update_part(
    part_id: str,
    payload: Annotated[
        SparePartUpdateRequest,
        Body(openapi_examples=_UPDATE_PART_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SparePartItemPayload]:
    """Endpoint cập nhật linh kiện chỉ dành cho ADMIN."""
    updated_payload = PartService.update_part(
        db,
        part_id=part_id,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=updated_payload,
        message="Cập nhật thông tin linh kiện thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/{part_id}/compatibilities",
    response_model=ApiResponse[PartCompatibilityListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách dòng máy tương thích của linh kiện",
    description=(
        "Lấy toàn bộ bản ghi `part_compatibilities` gắn với `part_id` kèm thông tin "
        "`device_models` và `technical_note`."
    ),
)
def list_part_compatibilities(
    part_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[PartCompatibilityListPayload]:
    """Endpoint đọc tương thích dòng máy dành cho ADMIN và TECHNICIAN."""
    _ = current_user
    payload = PartService.list_compatibilities(db, part_id=part_id)
    return success_response(
        data=payload,
        message="Lấy danh sách dòng máy tương thích thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{part_id}/compatibilities",
    response_model=ApiResponse[PartCompatibilityAssignPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Gán 1 hoặc nhiều dòng máy tương thích cho linh kiện (Admin)",
    description=(
        "Gán ánh xạ N-M vào `part_compatibilities` cho AI & Android Picker; chặn trùng cặp "
        "`(part_id, model_id)` với HTTP 409."
    ),
)
def assign_part_compatibilities(
    part_id: str,
    payload: Annotated[
        PartCompatibilityAssignRequest,
        Body(openapi_examples=_COMPATIBILITY_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[PartCompatibilityAssignPayload]:
    """Endpoint gán tương thích linh kiện - dòng máy chỉ dành cho ADMIN."""
    assign_payload = PartService.assign_compatibilities(
        db,
        part_id=part_id,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=assign_payload,
        message="Gán tương thích linh kiện với dòng máy thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.delete(
    "/{part_id}/compatibilities",
    response_model=ApiResponse[PartCompatibilityDeletePayload],
    status_code=http_status.HTTP_200_OK,
    summary="Xóa ánh xạ tương thích linh kiện - dòng máy (Admin)",
    description=(
        "Gỡ một dòng máy khỏi danh sách tương thích của linh kiện theo `model_id` hoặc "
        "`compatibility_id`."
    ),
)
def delete_part_compatibility(
    part_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    model_id: Annotated[
        str | None,
        Query(max_length=36, description="Mã dòng máy cần gỡ khỏi danh sách tương thích"),
    ] = None,
    compatibility_id: Annotated[
        str | None,
        Query(max_length=36, description="ID bản ghi part_compatibilities cần xóa"),
    ] = None,
) -> ApiResponse[PartCompatibilityDeletePayload]:
    """Endpoint xóa tương thích dòng máy chỉ dành cho ADMIN."""
    delete_payload = PartService.delete_compatibility(
        db,
        part_id=part_id,
        model_id=model_id,
        compatibility_id=compatibility_id,
        actor=current_user,
    )
    return success_response(
        data=delete_payload,
        message="Đã gỡ ánh xạ tương thích linh kiện với dòng máy",
        code=http_status.HTTP_200_OK,
    )
