from enum import StrEnum


class UserRole(StrEnum):
    """Vai trò người dùng cho phân quyền RBAC."""

    ADMIN = "ADMIN"
    TECHNICIAN = "TECHNICIAN"
    SALESPERSON = "SALESPERSON"


class CustomerType(StrEnum):
    """Phân loại khách hàng giao dịch (bán máy cũ / mua máy / cả hai)."""

    SELLER = "SELLER"
    BUYER = "BUYER"
    BOTH = "BOTH"


class DeviceType(StrEnum):
    """Loại thiết bị được hỗ trợ trong phạm vi hệ thống."""

    SMARTPHONE = "SMARTPHONE"
    TABLET_SIM = "TABLET_SIM"


class DeviceStatus(StrEnum):
    """9 trạng thái tuần tự trong vòng đời thiết bị (BR-02)."""

    PENDING_INSPECTION = "PENDING_INSPECTION"
    INSPECTING = "INSPECTING"
    RETURNED_TO_SELLER = "RETURNED_TO_SELLER"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    REFURBISHING = "REFURBISHING"
    LOCKED = "LOCKED"
    READY_FOR_SALE = "READY_FOR_SALE"
    SOLD = "SOLD"
    IN_WARRANTY = "IN_WARRANTY"


class ImageType(StrEnum):
    """Loại ảnh thiết bị: 4 góc tiếp nhận BM-01, ảnh lỗi kiểm định và ảnh bảo hành."""

    FRONT = "FRONT"
    BACK = "BACK"
    LEFT_EDGE = "LEFT_EDGE"
    RIGHT_EDGE = "RIGHT_EDGE"
    INSPECTION_DEFECT = "INSPECTION_DEFECT"
    WARRANTY_INTAKE = "WARRANTY_INTAKE"


class OverallGrade(StrEnum):
    """Phân hạng chất lượng sau chấm điểm BM-02 (BR-03)."""

    A = "A"
    B = "B"
    C = "C"
    REJECTED = "REJECTED"


class InspectionResultStatus(StrEnum):
    """Kết quả đánh giá từng hạng mục CK01-CK25."""

    PASS = "PASS"
    DEGRADED = "DEGRADED"
    FAIL_REPLACE = "FAIL_REPLACE"


class PaymentMethod(StrEnum):
    """Phương thức thanh toán hóa đơn bán lẻ."""

    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"
    CARD = "CARD"


class WarrantyTicketStatus(StrEnum):
    """Trạng thái xử lý phiếu bảo hành điện tử (TR-08)."""

    RECEIVED = "RECEIVED"
    DIAGNOSING = "DIAGNOSING"
    REPAIRING = "REPAIRING"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
