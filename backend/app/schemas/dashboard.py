from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import DeviceStatus, OverallGrade, PaymentMethod
from app.schemas.part import StockWarningLevel


class DashboardPeriodPayload(BaseModel):
    """Thông tin khung thời gian áp dụng cho bộ số liệu thống kê."""

    date_from: date | None = Field(
        default=None,
        description="Ngày bắt đầu lọc dữ liệu (tính từ 00:00:00), null nếu xem toàn thời gian",
    )
    date_to: date | None = Field(
        default=None,
        description=(
            "Ngày kết thúc lọc dữ liệu (tính trọn ngày đến 23:59:59), "
            "null nếu xem toàn thời gian"
        ),
    )
    is_filtered: bool = Field(
        default=False,
        description="True nếu đang lọc theo khoảng ngày date_from/date_to",
    )
    generated_at: datetime = Field(
        description="Thời điểm tổng hợp bộ số liệu Dashboard",
    )


class DashboardKpiSummaryPayload(BaseModel):
    """Các chỉ số KPI tổng quan hiển thị trên hàng thẻ đầu trang Dashboard (Hình 3.8)."""

    total_devices: int = Field(ge=0, description="Tổng số thiết bị tiếp nhận trong kỳ")
    in_progress_devices: int = Field(
        ge=0,
        description=(
            "Số thiết bị đang trong quy trình xử lý nội bộ "
            "(Chờ kiểm định, Đang kiểm định, Chờ duyệt kho, Đang thay LK, Đã khóa chờ dán tem)"
        ),
    )
    ready_for_sale_devices: int = Field(ge=0, description="Số thiết bị sẵn sàng bán")
    sold_devices: int = Field(ge=0, description="Số thiết bị đang ở trạng thái Đã bán")
    in_warranty_devices: int = Field(ge=0, description="Số thiết bị đang bảo hành")
    returned_to_seller_devices: int = Field(
        ge=0,
        description="Số thiết bị đã hoàn trả người bán (loại Cổng 1 hoặc từ chối giá Cổng 2)",
    )
    total_inspections: int = Field(ge=0, description="Tổng số phiếu kiểm định BM-02 trong kỳ")
    average_inspection_score: float | None = Field(
        default=None,
        description="Điểm sức khỏe trung bình (0–100) của các phiếu kiểm định trong kỳ",
    )
    pass_rate_percent: float = Field(
        ge=0,
        le=100,
        description="Tỷ lệ phiếu đạt chuẩn (Hạng A/B/C, không bị REJECTED) tính theo %",
    )
    rejected_rate_percent: float = Field(
        ge=0,
        le=100,
        description="Tỷ lệ phiếu bị loại (REJECTED) tính theo %",
    )
    sold_invoices_count: int = Field(ge=0, description="Tổng số hóa đơn bán lẻ trong kỳ")
    total_revenue: Decimal = Field(
        ge=0,
        description="Tổng doanh thu bán lẻ trong kỳ (VNĐ)",
    )
    average_order_value: Decimal = Field(
        ge=0,
        description="Giá trị trung bình mỗi đơn bán lẻ trong kỳ (VNĐ)",
    )
    total_replacement_cost: Decimal = Field(
        ge=0,
        description="Tổng giá trị linh kiện đã xuất thay thế trong kỳ (VNĐ)",
    )
    low_stock_parts_count: int = Field(
        ge=0,
        description=(
            "Tổng số mã linh kiện đang dưới hoặc bằng ngưỡng tồn tối thiểu "
            "(bao gồm cả hết hàng)"
        ),
    )
    out_of_stock_parts_count: int = Field(
        ge=0,
        description="Tổng số mã linh kiện đang hết hàng (stock_quantity = 0)",
    )
    open_warranty_tickets_count: int = Field(
        ge=0,
        description="Số phiếu bảo hành hiện đang mở cần theo dõi (RECEIVED/DIAGNOSING/REPAIRING)",
    )
    total_warranty_tickets_in_period: int = Field(
        ge=0,
        description="Tổng số phiếu bảo hành tiếp nhận trong kỳ lọc",
    )


class DashboardStatusCountItem(BaseModel):
    """Phân bổ thiết bị theo từng trạng thái trong 9 bước vòng đời (BR-02)."""

    status: DeviceStatus
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class DashboardGradeCountItem(BaseModel):
    """Phân bổ cơ cấu xếp hạng chất lượng (A, B, C, REJECTED)."""

    grade: OverallGrade
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)
    average_score: float | None = None


class DashboardCriteriaGroupFailureItem(BaseModel):
    """Thống kê tỷ lệ lỗi phát hiện theo từng nhóm hạng mục BM-02."""

    group_name: str = Field(description="Tên nhóm hạng mục trong bộ tiêu chí BM-02")
    criteria_count: int = Field(ge=0, description="Số tiêu chí CKxx thuộc nhóm")
    total_checks: int = Field(ge=0, description="Tổng lượt đánh giá thuộc nhóm trong kỳ")
    pass_count: int = Field(ge=0, description="Số lượt đạt chuẩn (PASS)")
    degraded_count: int = Field(ge=0, description="Số lượt suy giảm (DEGRADED)")
    fail_replace_count: int = Field(ge=0, description="Số lượt hỏng cần thay (FAIL_REPLACE)")
    defect_count: int = Field(
        ge=0,
        description="Tổng lượt phát hiện lỗi (DEGRADED + FAIL_REPLACE)",
    )
    defect_rate_percent: float = Field(
        ge=0,
        le=100,
        description="Tỷ lệ hạng mục lỗi trên tổng lượt đánh giá của nhóm (%)",
    )
    affected_records_count: int = Field(
        ge=0,
        description="Số phiếu kiểm định có ít nhất 1 mục lỗi thuộc nhóm này",
    )
    affected_records_rate_percent: float = Field(
        ge=0,
        le=100,
        description="Tỷ lệ phiếu kiểm định bị lỗi ở nhóm này trên tổng phiếu trong kỳ (%)",
    )
    average_deducted_points: float = Field(
        ge=0,
        description="Điểm trừ trung bình trên mỗi lượt phát hiện lỗi trong nhóm",
    )


class DashboardRevenuePoint(BaseModel):
    """Một điểm dữ liệu chuỗi thời gian doanh thu bán lẻ (theo ngày hoặc theo tháng)."""

    bucket_key: str = Field(description="Khóa mốc thời gian chuẩn ISO (YYYY-MM-DD hoặc YYYY-MM)")
    label: str = Field(description="Nhãn hiển thị tiếng Việt (DD/MM hoặc MM/YYYY)")
    revenue: Decimal = Field(ge=0, description="Tổng doanh thu trong mốc thời gian (VNĐ)")
    invoices_count: int = Field(ge=0, description="Số hóa đơn bán lẻ trong mốc thời gian")
    average_order_value: Decimal = Field(ge=0, description="Giá trị đơn trung bình (VNĐ)")


class DashboardPaymentMethodItem(BaseModel):
    """Phân bổ doanh thu theo phương thức thanh toán."""

    payment_method: PaymentMethod
    invoices_count: int = Field(ge=0)
    revenue: Decimal = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class DashboardLowStockPartItem(BaseModel):
    """Thông tin linh kiện dưới ngưỡng tồn kho tối thiểu (idx_spare_parts_low_stock)."""

    part_id: str
    part_code: str
    part_name: str
    category: str
    unit_price: Decimal = Field(ge=0)
    stock_quantity: int = Field(ge=0)
    min_stock_threshold: int = Field(ge=0)
    deficit_quantity: int = Field(
        ge=0,
        description="Số lượng cần nhập thêm tối thiểu để đạt ngưỡng an toàn",
    )
    stock_warning_level: StockWarningLevel


class DashboardStatsPayload(BaseModel):
    """Payload tổng hợp toàn diện cho trang Dashboard Thống kê KPI (FR-12, RDL-09-US-001)."""

    period: DashboardPeriodPayload
    kpi: DashboardKpiSummaryPayload
    status_counts: dict[str, int] = Field(
        description="Bảng đếm số thiết bị theo đủ 9 khóa trạng thái vòng đời BR-02",
    )
    status_breakdown: list[DashboardStatusCountItem] = Field(
        description="Danh sách theo thứ tự chuẩn 9 trạng thái kèm tỷ lệ phần trăm",
    )
    grade_counts: dict[str, int] = Field(
        description="Bảng đếm phiếu kiểm định theo đủ 4 hạng A, B, C, REJECTED",
    )
    grade_breakdown: list[DashboardGradeCountItem] = Field(
        description="Cơ cấu phân hạng chất lượng kèm tỷ lệ % và điểm trung bình",
    )
    criteria_group_failure_rates: list[DashboardCriteriaGroupFailureItem] = Field(
        description="Tỷ lệ lỗi theo từng nhóm hạng mục BM-02 (sắp xếp theo thứ tự biểu mẫu)",
    )
    revenue_granularity: Literal["day", "month"] = Field(
        description=(
            "Đơn vị gom chuỗi thời gian doanh thu "
            "(day khi <= 62 ngày, month khi > 62 ngày)"
        ),
    )
    revenue_series: list[DashboardRevenuePoint] = Field(
        description="Chuỗi thời gian doanh thu bán lẻ & số hóa đơn",
    )
    payment_method_breakdown: list[DashboardPaymentMethodItem] = Field(
        description="Cơ cấu doanh thu theo phương thức thanh toán",
    )
    low_stock_parts: list[DashboardLowStockPartItem] = Field(
        description="Danh sách linh kiện cần nhập bổ sung (ưu tiên hết hàng lên đầu)",
    )
    low_stock_total: int = Field(
        ge=0,
        description="Tổng số mã linh kiện đang dưới hoặc bằng ngưỡng tồn tối thiểu",
    )
    out_of_stock_total: int = Field(
        ge=0,
        description="Tổng số mã linh kiện đang hết hàng (stock_quantity = 0)",
    )
