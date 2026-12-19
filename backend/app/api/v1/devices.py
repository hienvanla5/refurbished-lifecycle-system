from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Path, Query, UploadFile
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import DeviceStatus, ImageType, User, UserRole
from app.schemas import (
    ApiResponse,
    DeviceDetailPayload,
    DeviceImageUploadPayload,
    DeviceListPayload,
    DeviceQrLabelPayload,
    DeviceReceivePayload,
    DeviceReceiveRequest,
    DeviceReplacementsByImeiPayload,
    MarkDeviceReadyPayload,
    MarkDeviceReadyRequest,
    ReleaseInspectionPayload,
    ReleaseInspectionRequest,
    StartInspectionPayload,
    success_response,
)
from app.services import DeviceService, PartService, QRPassportService

router = APIRouter(prefix="/devices", tags=["Device Intake & Lifecycle (BM-01)"])

_RECEIVE_OPENAPI_EXAMPLES = {
    "new_seller_bm01": {
        "summary": "1. Tiếp nhận máy mới kèm thông tin người bán (BM-01)",
        "description": "Gửi object `seller` mới (KHÔNG gửi `seller_id` đồng thời).",
        "value": {
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "353912345678901",
            "imei_2": "353912345678902",
            "serial_number": "F2LX9876Q1MN",
            "color": "Deep Purple",
            "accessories_note": "Thân máy trần, kèm hộp gốc",
            "initial_condition_note": "Trầy nhẹ góc dưới, màn hình không nứt",
            "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
            "seller": {
                "full_name": "Nguyễn Văn An",
                "phone_number": "0909123456",
                "cccd_number": "001099000123",
                "address": "123 Nguyễn Trãi, Thanh Xuân, Hà Nội",
            },
        },
    },
    "usb_scanner_newline": {
        "summary": "2. Mô phỏng đầu đọc mã vạch USB (IMEI kèm \\r\\n)",
        "description": "Backend tự động cắt khoảng trắng/Enter ở cuối IMEI trước khi validate.",
        "value": {
            "model_id": "mdl-samsung-s23u-256",
            "imei_1": "353912345678911\r\n",
            "color": "Phantom Black",
            "seller": {
                "full_name": "Trần Thị Minh",
                "phone_number": "0912345678",
                "cccd_number": "001195000789",
            },
        },
    },
    "existing_seller_id": {
        "summary": "3. Tái sử dụng seller_id khách hàng đã có",
        "description": (
            "Chỉ gửi `seller_id` (lấy `seller_id` từ lần tiếp nhận trước) và bỏ `seller`."
        ),
        "value": {
            "model_id": "mdl-apple-ipadair5-64",
            "imei_1": "353912345678921",
            "color": "Starlight",
            "seller_id": "<dán seller_id vừa tạo ở bước 1>",
        },
    },
}


@router.get(
    "",
    response_model=ApiResponse[DeviceListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách thiết bị phân trang, lọc 9 trạng thái & tìm IMEI/Serial",
    description=(
        "Truy vấn danh sách thiết bị có phân trang; hỗ trợ lọc theo 1 trong 9 trạng thái "
        "vòng đời (BR-02), tìm kiếm theo IMEI 1/2, Serial Number hoặc mã phiếu REC-..., "
        "và lọc riêng hàng đợi kiểm định đủ 4 ảnh góc (`ready_for_inspection_queue=true`)."
    ),
)
def list_devices(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[
        DeviceStatus | None,
        Query(description="Lọc theo 1 trong 9 trạng thái vòng đời (BR-02)"),
    ] = None,
    statuses: Annotated[
        list[DeviceStatus] | None,
        Query(description="Lọc theo nhiều trạng thái thuộc 1 nhóm giai đoạn vận hành"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Tìm theo IMEI 1, IMEI 2, Serial Number hoặc mã phiếu tiếp nhận",
        ),
    ] = None,
    ready_for_inspection_queue: Annotated[
        bool,
        Query(
            description=(
                "Đặt true để chỉ lấy máy ở PENDING_INSPECTION đã đủ 4 ảnh góc BM-01 (TR-01)"
            )
        ),
    ] = False,
    sort_by: Annotated[
        Literal["created_at", "latest_score", "price", "status"],
        Query(description="Trường sắp xếp danh sách (created_at, latest_score, price, status)"),
    ] = "created_at",
    sort_dir: Annotated[
        Literal["asc", "desc"],
        Query(description="Chiều sắp xếp (asc hoặc desc)"),
    ] = "desc",
    page: Annotated[
        int,
        Query(ge=1, description="Số trang cần lấy (bắt đầu từ 1)"),
    ] = 1,
    page_size: Annotated[
        int,
        Query(ge=1, le=100, description="Số lượng thiết bị trên mỗi trang (1-100)"),
    ] = 20,
) -> ApiResponse[DeviceListPayload]:
    """Endpoint tra cứu danh sách thiết bị dành cho ADMIN, SALESPERSON và TECHNICIAN."""
    _ = current_user
    list_payload = DeviceService.list_devices(
        db,
        status=status,
        statuses=statuses,
        search=search,
        ready_for_inspection_queue=ready_for_inspection_queue,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    return success_response(
        data=list_payload,
        message="Lấy danh sách thiết bị thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/by-imei/{imei}/replacements",
    response_model=ApiResponse[DeviceReplacementsByImeiPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Tra cứu lịch sử thay thế linh kiện theo IMEI (FR-06)",
    description=(
        "Tra cứu toàn bộ lịch sử xuất kho & thay thế linh kiện gắn với IMEI 15 chữ số "
        "(khớp cả IMEI 1/2 và hỗ trợ thiết bị thu mua lại nhiều vòng đời theo BR-01; không "
        "trả PII khách hàng theo BR-06)."
    ),
)
def get_device_replacements_by_imei(
    imei: Annotated[
        str,
        Path(
            min_length=15,
            max_length=15,
            pattern=r"^[0-9]{15}$",
            description="Mã IMEI gồm đúng 15 chữ số ASCII (0-9)",
        ),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceReplacementsByImeiPayload]:
    """Endpoint tra cứu lịch sử thay thế linh kiện theo IMEI dành cho mọi vai trò xác thực."""
    _ = current_user
    replacements_payload = PartService.get_device_replacements_by_imei(
        db,
        imei=imei,
    )
    return success_response(
        data=replacements_payload,
        message="Tra cứu lịch sử thay thế linh kiện theo IMEI thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/{device_id}",
    response_model=ApiResponse[DeviceDetailPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Chi tiết thiết bị, ảnh 4 góc, timeline tổng hợp & masking PII",
    description=(
        "Trả về hồ sơ chi tiết thiết bị, danh sách ảnh, thông tin người bán đã che SĐT/CCCD "
        "(NFR-03), tóm tắt kiểm định/thay thế/hóa đơn/bảo hành và dòng thời gian sự kiện "
        "do LifecycleTimelineService tổng hợp từ 6 bảng nghiệp vụ & audit_logs."
    ),
)
def get_device_detail(
    device_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceDetailPayload]:
    """Endpoint xem chi tiết thiết bị & timeline dành cho mọi vai trò đã xác thực."""
    detail_payload = DeviceService.get_device_detail(
        db,
        device_id=device_id,
        actor=current_user,
    )
    return success_response(
        data=detail_payload,
        message="Lấy chi tiết thiết bị thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/receive",
    response_model=ApiResponse[DeviceReceivePayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Tiếp nhận thiết bị cũ theo mẫu BM-01",
    description=(
        "Tạo hồ sơ tiếp nhận BM-01, kiểm tra định dạng IMEI 15 chữ số và quy tắc "
        "Partial Unique Index BR-01 (chặn IMEI đang xử lý, cho phép thu mua lại máy đã "
        "SOLD hoặc RETURNED_TO_SELLER) và sinh mã phiếu REC-YYYYMMDD-XXXX. "
        "Lưu ý: chỉ truyền `seller` (khách mới) HOẶC `seller_id` (khách có sẵn)."
    ),
)
def receive_device(
    payload: Annotated[
        DeviceReceiveRequest,
        Body(openapi_examples=_RECEIVE_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceReceivePayload]:
    """Endpoint tiếp nhận thiết bị đầu vào dành cho SALESPERSON và ADMIN."""
    device_payload = DeviceService.receive_device(
        session=db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=device_payload,
        message="Tạo phiếu tiếp nhận thiết bị thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.post(
    "/{device_id}/images",
    response_model=ApiResponse[DeviceImageUploadPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Tải ảnh thiết bị multipart và kiểm tra đủ 4 ảnh góc (TR-01)",
    description=(
        "Lưu tệp ảnh JPG/PNG/WEBP vào thư mục uploads theo image_type "
        "(FRONT, BACK, LEFT_EDGE, RIGHT_EDGE, INSPECTION_DEFECT, WARRANTY_INTAKE) "
        "và ghi nhận vào bảng device_images. Đặt `confirm_queue=true` để xác nhận "
        "máy đã đủ 4 ảnh góc BM-01 vào hàng đợi kiểm định (trả HTTP 400 nếu còn thiếu)."
    ),
)
def upload_device_image(
    device_id: str,
    image_type: Annotated[
        ImageType,
        Form(description="Loại ảnh thiết bị (4 góc BM-01, ảnh lỗi kiểm định hoặc ảnh bảo hành)"),
    ],
    file: Annotated[
        UploadFile,
        File(description="Tệp ảnh định dạng JPG, PNG hoặc WEBP (tối đa 10MB)"),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.TECHNICIAN, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    confirm_queue: Annotated[
        bool,
        Form(
            description=(
                "Đặt true để kiểm tra đủ cả 4 ảnh góc BM-01 trước khi vào hàng đợi (TR-01)"
            )
        ),
    ] = False,
) -> ApiResponse[DeviceImageUploadPayload]:
    """Endpoint tải ảnh thiết bị multipart dành cho SALESPERSON, TECHNICIAN và ADMIN (IMP-08)."""
    upload_payload = DeviceService.upload_device_image(
        session=db,
        device_id=device_id,
        image_type=image_type,
        upload_file=file,
        actor=current_user,
        confirm_queue=confirm_queue,
    )
    msg = (
        "Tải ảnh và hoàn tất đủ 4 ảnh góc BM-01 thành công"
        if upload_payload.has_required_images
        else "Tải ảnh thiết bị thành công"
    )
    return success_response(
        data=upload_payload,
        message=msg,
        code=http_status.HTTP_201_CREATED,
    )


@router.post(
    "/{device_id}/start-inspection",
    response_model=ApiResponse[StartInspectionPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Kỹ thuật viên khóa nhận máy kiểm định (PENDING_INSPECTION -> INSPECTING)",
    description=(
        "Chuyển trạng thái nguyên tử từ `PENDING_INSPECTION` sang `INSPECTING` bằng khóa hàng "
        "`SELECT ... FOR UPDATE` nhằm chặn 2 kỹ thuật viên nhận kiểm trùng cùng một thiết bị "
        "(HTTP 409, TR-02), đồng thời kiểm tra điều kiện đủ 4 ảnh góc BM-01 (TR-01)."
    ),
)
def start_inspection(
    device_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[StartInspectionPayload]:
    """Endpoint nhận máy kiểm định BM-02 dành riêng cho vai trò TECHNICIAN."""
    start_payload = DeviceService.start_inspection(
        session=db,
        device_id=device_id,
        actor=current_user,
    )
    return success_response(
        data=start_payload,
        message="Đã khóa nhận máy và bắt đầu kiểm định kỹ thuật",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{device_id}/release-inspection",
    response_model=ApiResponse[ReleaseInspectionPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Admin nhả khóa máy kẹt kiểm định (INSPECTING -> PENDING_INSPECTION)",
    description=(
        "Chỉ dành cho `ADMIN`. Khóa hàng nguyên tử `SELECT ... FOR UPDATE` để đưa thiết bị "
        "đang bị giữ ở `INSPECTING` (chưa có phiếu kiểm định `BM-02` nộp lên hệ thống) trở lại "
        "`PENDING_INSPECTION` cho kỹ thuật viên khác tiếp nhận, đồng thời ghi `AuditLog` "
        "(`RELEASE_INSPECTION`). Trả HTTP 409 nếu máy không ở `INSPECTING` hoặc đã nộp phiếu."
    ),
)
def release_inspection(
    device_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: Annotated[
        ReleaseInspectionRequest | None,
        Body(
            openapi_examples={
                "with_reason": {
                    "summary": "Nhả khóa có ghi rõ lý do điều phối lại",
                    "value": {
                        "reason": (
                            "Kỹ thuật viên nghỉ đột xuất, trả thiết bị về hàng đợi để phân công lại"
                        )
                    },
                },
                "empty_body": {
                    "summary": "Nhả khóa nhanh không kèm lý do",
                    "value": {},
                },
            },
        ),
    ] = None,
) -> ApiResponse[ReleaseInspectionPayload]:
    """Endpoint Quản trị viên nhả khóa máy kẹt ở INSPECTING về lại hàng đợi kiểm định."""
    release_payload = DeviceService.release_inspection(
        session=db,
        device_id=device_id,
        payload=payload or ReleaseInspectionRequest(),
        actor=current_user,
    )
    return success_response(
        data=release_payload,
        message="Đã nhả khóa kiểm định và đưa thiết bị trở lại hàng đợi chờ kiểm định",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/{device_id}/qr-label",
    response_model=ApiResponse[DeviceQrLabelPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Xem / in lại tem QR chỉ đọc bằng thư viện qrcode (TR-06)",
    description=(
        "Endpoint HTTP GET **tuyệt đối chỉ đọc**: render ảnh tem QR PNG từ token 64 ký tự "
        "đã cấp khi khóa phiếu (`is_locked=true`), giữ nguyên token cố định khi in lại và "
        "KHÔNG thay đổi trạng thái thiết bị (`LOCKED` giữ nguyên `LOCKED`). Hỗ trợ "
        "`SALESPERSON`, `ADMIN` và quyền chỉ đọc cho `TECHNICIAN` (`can_mark_ready=false` "
        "phục vụ xem/in tem kiểm định trên Android theo H01 Mục 7a). Trả HTTP 409 nếu "
        "phiếu kiểm định chưa được duyệt khóa."
    ),
)
def get_device_qr_label(
    device_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceQrLabelPayload]:
    """Endpoint xuất dữ liệu & ảnh tem QR chỉ đọc cho SALESPERSON, ADMIN và TECHNICIAN (IMP-08)."""
    qr_label_payload = QRPassportService.get_device_qr_label(
        db,
        device_id=device_id,
        actor=current_user,
    )
    return success_response(
        data=qr_label_payload,
        message="Tạo dữ liệu tem QR thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{device_id}/mark-ready",
    response_model=ApiResponse[MarkDeviceReadyPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Xác nhận đã in & dán tem QR — chuyển LOCKED -> READY_FOR_SALE (TR-06)",
    description=(
        "Chuyển trạng thái nguyên tử từ `LOCKED` sang `READY_FOR_SALE` bằng khóa hàng "
        "`SELECT ... FOR UPDATE` sau khi nhân viên xác nhận đã dán tem QR lên thiết bị, "
        "đồng thời ghi `AuditLog(DEVICE_MARK_READY)`. Trả HTTP 409 nếu phiếu chưa khóa hoặc "
        "thiết bị không ở trạng thái `LOCKED`."
    ),
)
def mark_device_ready(
    device_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: Annotated[
        MarkDeviceReadyRequest | None,
        Body(
            openapi_examples={
                "default_confirm": {
                    "summary": "Xác nhận đã dán tem QR lên thiết bị",
                    "value": {
                        "note": "Đã in và dán tem QR lên mặt lưng thiết bị, đưa lên kệ bán lẻ"
                    },
                },
                "empty_body": {
                    "summary": "Xác nhận nhanh không cần ghi chú",
                    "value": {},
                },
            },
        ),
    ] = None,
) -> ApiResponse[MarkDeviceReadyPayload]:
    """Endpoint xác nhận dán tem QR sẵn sàng bán dành cho SALESPERSON và ADMIN."""
    ready_payload = QRPassportService.mark_device_ready(
        db,
        device_id=device_id,
        payload=payload or MarkDeviceReadyRequest(),
        actor=current_user,
    )
    return success_response(
        data=ready_payload,
        message="Đã xác nhận dán tem QR và chuyển thiết bị sang trạng thái sẵn sàng bán",
        code=http_status.HTTP_200_OK,
    )
