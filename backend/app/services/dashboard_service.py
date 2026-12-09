from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.core.exceptions import UnprocessableEntityError
from app.models import DeviceStatus, OverallGrade, PaymentMethod
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    DashboardCriteriaGroupFailureItem,
    DashboardGradeCountItem,
    DashboardKpiSummaryPayload,
    DashboardLowStockPartItem,
    DashboardPaymentMethodItem,
    DashboardPeriodPayload,
    DashboardRevenuePoint,
    DashboardStatsPayload,
    DashboardStatusCountItem,
)
from app.schemas.part import StockWarningLevel

_MONEY_QUANT = Decimal("0.01")
_DAILY_GRANULARITY_MAX_DAYS = 62

_ORDERED_DEVICE_STATUSES: tuple[DeviceStatus, ...] = (
    DeviceStatus.PENDING_INSPECTION,
    DeviceStatus.INSPECTING,
    DeviceStatus.WAITING_APPROVAL,
    DeviceStatus.REFURBISHING,
    DeviceStatus.LOCKED,
    DeviceStatus.READY_FOR_SALE,
    DeviceStatus.SOLD,
    DeviceStatus.IN_WARRANTY,
    DeviceStatus.RETURNED_TO_SELLER,
)

_IN_PROGRESS_STATUSES: tuple[DeviceStatus, ...] = (
    DeviceStatus.PENDING_INSPECTION,
    DeviceStatus.INSPECTING,
    DeviceStatus.WAITING_APPROVAL,
    DeviceStatus.REFURBISHING,
    DeviceStatus.LOCKED,
)

_ORDERED_GRADES: tuple[OverallGrade, ...] = (
    OverallGrade.A,
    OverallGrade.B,
    OverallGrade.C,
    OverallGrade.REJECTED,
)

_ORDERED_PAYMENT_METHODS: tuple[PaymentMethod, ...] = (
    PaymentMethod.CASH,
    PaymentMethod.BANK_TRANSFER,
    PaymentMethod.CARD,
)


def _round_money(value: Decimal) -> Decimal:
    return value.quantize(_MONEY_QUANT, rounding=ROUND_HALF_UP)


def _round_percent(part: int | Decimal, total: int | Decimal) -> float:
    if not total:
        return 0.0
    return round(float(part) * 100.0 / float(total), 1)


def _resolve_revenue_granularity(
    *,
    date_from: date | None,
    date_to: date | None,
    min_sold_at: datetime | None,
    max_sold_at: datetime | None,
) -> Literal["day", "month"]:
    if date_from is not None and date_to is not None:
        span_days = (date_to - date_from).days + 1
        return "day" if span_days <= _DAILY_GRANULARITY_MAX_DAYS else "month"

    if min_sold_at is not None and max_sold_at is not None:
        span_days = (max_sold_at.date() - min_sold_at.date()).days + 1
        return "day" if span_days <= _DAILY_GRANULARITY_MAX_DAYS else "month"

    return "day"


class DashboardService:
    """Tầng Service tổng hợp bộ chỉ số KPI, biểu đồ lỗi, phân hạng và cảnh báo kho (BE-031)."""

    @staticmethod
    def get_dashboard_stats(
        db: Session,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
        low_stock_limit: int = 20,
    ) -> DashboardStatsPayload:
        if date_from is not None and date_to is not None and date_from > date_to:
            raise UnprocessableEntityError(
                message="Ngày bắt đầu không được lớn hơn ngày kết thúc",
                errors=[
                    {
                        "field": "date_from",
                        "message": "Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc",
                        "type": "invalid_date_range",
                    }
                ],
            )

        start_dt = datetime.combine(date_from, time.min) if date_from is not None else None
        end_dt_exclusive = (
            datetime.combine(date_to + timedelta(days=1), time.min)
            if date_to is not None
            else None
        )

        # 1. Thống kê 9 trạng thái thiết bị (BR-02)
        raw_status_counts = DashboardRepository.get_device_status_counts(
            db,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        status_counts: dict[str, int] = {
            st.value: raw_status_counts.get(st.value, 0) for st in _ORDERED_DEVICE_STATUSES
        }
        total_devices = sum(status_counts.values())
        in_progress_devices = sum(status_counts[st.value] for st in _IN_PROGRESS_STATUSES)
        status_breakdown = [
            DashboardStatusCountItem(
                status=st,
                count=status_counts[st.value],
                percentage=_round_percent(status_counts[st.value], total_devices),
            )
            for st in _ORDERED_DEVICE_STATUSES
        ]

        # 2. Thống kê phiếu kiểm định & phân hạng chất lượng (A/B/C/REJECTED)
        total_inspections, avg_inspection_score = (
            DashboardRepository.get_inspection_overall_summary(
                db,
                start_dt=start_dt,
                end_dt_exclusive=end_dt_exclusive,
            )
        )
        raw_grade_rows = DashboardRepository.get_inspection_grade_stats(
            db,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        grade_map: dict[str, tuple[int, float | None]] = {
            grade: (count, avg_score) for grade, count, avg_score in raw_grade_rows
        }
        grade_counts: dict[str, int] = {
            grade.value: grade_map.get(grade.value, (0, None))[0] for grade in _ORDERED_GRADES
        }
        grade_breakdown = [
            DashboardGradeCountItem(
                grade=grade,
                count=grade_counts[grade.value],
                percentage=_round_percent(grade_counts[grade.value], total_inspections),
                average_score=(
                    round(grade_map[grade.value][1], 1)
                    if grade.value in grade_map and grade_map[grade.value][1] is not None
                    else None
                ),
            )
            for grade in _ORDERED_GRADES
        ]
        rejected_count = grade_counts[OverallGrade.REJECTED.value]
        passed_inspections = max(0, total_inspections - rejected_count)

        # 3. Tỷ lệ lỗi theo các nhóm hạng mục BM-02
        criteria_groups = DashboardRepository.get_criteria_groups_catalog(db)
        group_aggregates = DashboardRepository.get_criteria_group_failure_aggregates(
            db,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        criteria_group_failure_rates: list[DashboardCriteriaGroupFailureItem] = []
        for group_name, criteria_count in criteria_groups:
            agg = group_aggregates.get(group_name, {})
            total_checks = int(agg.get("total_checks", 0))
            pass_count = int(agg.get("pass_count", 0))
            degraded_count = int(agg.get("degraded_count", 0))
            fail_replace_count = int(agg.get("fail_replace_count", 0))
            defect_count = degraded_count + fail_replace_count
            affected_records = int(agg.get("affected_records_count", 0))
            defect_deducted_sum = int(agg.get("defect_deducted_sum", 0))
            avg_deducted = (
                round(defect_deducted_sum / defect_count, 1) if defect_count > 0 else 0.0
            )
            criteria_group_failure_rates.append(
                DashboardCriteriaGroupFailureItem(
                    group_name=group_name,
                    criteria_count=criteria_count,
                    total_checks=total_checks,
                    pass_count=pass_count,
                    degraded_count=degraded_count,
                    fail_replace_count=fail_replace_count,
                    defect_count=defect_count,
                    defect_rate_percent=_round_percent(defect_count, total_checks),
                    affected_records_count=affected_records,
                    affected_records_rate_percent=_round_percent(
                        affected_records,
                        total_inspections,
                    ),
                    average_deducted_points=avg_deducted,
                )
            )

        # 4. Doanh thu bán lẻ, chuỗi thời gian & cơ cấu thanh toán
        sold_invoices_count, raw_total_revenue, min_sold_at, max_sold_at = (
            DashboardRepository.get_sales_summary(
                db,
                start_dt=start_dt,
                end_dt_exclusive=end_dt_exclusive,
            )
        )
        total_revenue = _round_money(raw_total_revenue)
        average_order_value = (
            _round_money(total_revenue / Decimal(sold_invoices_count))
            if sold_invoices_count > 0
            else Decimal("0.00")
        )

        granularity = _resolve_revenue_granularity(
            date_from=date_from,
            date_to=date_to,
            min_sold_at=min_sold_at,
            max_sold_at=max_sold_at,
        )
        raw_series = DashboardRepository.get_sales_revenue_series(
            db,
            granularity=granularity,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        revenue_series: list[DashboardRevenuePoint] = []
        for bucket_dt, inv_count, rev_val in raw_series:
            bucket_money = _round_money(rev_val)
            bucket_avg = (
                _round_money(bucket_money / Decimal(inv_count))
                if inv_count > 0
                else Decimal("0.00")
            )
            if granularity == "day":
                bucket_key = bucket_dt.strftime("%Y-%m-%d")
                label = bucket_dt.strftime("%d/%m")
            else:
                bucket_key = bucket_dt.strftime("%Y-%m")
                label = bucket_dt.strftime("%m/%Y")
            revenue_series.append(
                DashboardRevenuePoint(
                    bucket_key=bucket_key,
                    label=label,
                    revenue=bucket_money,
                    invoices_count=inv_count,
                    average_order_value=bucket_avg,
                )
            )

        raw_payment_breakdown = DashboardRepository.get_payment_method_breakdown(
            db,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        payment_method_breakdown = [
            DashboardPaymentMethodItem(
                payment_method=method,
                invoices_count=raw_payment_breakdown.get(method.value, (0, Decimal("0.00")))[0],
                revenue=_round_money(
                    raw_payment_breakdown.get(method.value, (0, Decimal("0.00")))[1]
                ),
                percentage=_round_percent(
                    raw_payment_breakdown.get(method.value, (0, Decimal("0.00")))[1],
                    total_revenue,
                ),
            )
            for method in _ORDERED_PAYMENT_METHODS
        ]

        # 5. Chi phí thay linh kiện & bảo hành
        total_replacement_cost = _round_money(
            DashboardRepository.get_total_replacement_cost(
                db,
                start_dt=start_dt,
                end_dt_exclusive=end_dt_exclusive,
            )
        )
        open_warranty_count, period_warranty_count = DashboardRepository.get_warranty_counts(
            db,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )

        # 6. Cảnh báo linh kiện tồn thấp (dùng Partial Index idx_spare_parts_low_stock)
        low_parts_models, low_stock_total, out_of_stock_total = (
            DashboardRepository.get_low_stock_parts(db, limit=low_stock_limit)
        )
        low_stock_parts = [
            DashboardLowStockPartItem(
                part_id=part.part_id,
                part_code=part.part_code,
                part_name=part.part_name,
                category=part.category,
                unit_price=_round_money(Decimal(part.unit_price)),
                stock_quantity=int(part.stock_quantity),
                min_stock_threshold=int(part.min_stock_threshold),
                deficit_quantity=max(0, int(part.min_stock_threshold) - int(part.stock_quantity)),
                stock_warning_level=(
                    StockWarningLevel.OUT_OF_STOCK
                    if int(part.stock_quantity) == 0
                    else StockWarningLevel.LOW_STOCK
                ),
            )
            for part in low_parts_models
        ]

        kpi = DashboardKpiSummaryPayload(
            total_devices=total_devices,
            in_progress_devices=in_progress_devices,
            ready_for_sale_devices=status_counts[DeviceStatus.READY_FOR_SALE.value],
            sold_devices=status_counts[DeviceStatus.SOLD.value],
            in_warranty_devices=status_counts[DeviceStatus.IN_WARRANTY.value],
            returned_to_seller_devices=status_counts[DeviceStatus.RETURNED_TO_SELLER.value],
            total_inspections=total_inspections,
            average_inspection_score=(
                round(avg_inspection_score, 1) if avg_inspection_score is not None else None
            ),
            pass_rate_percent=_round_percent(passed_inspections, total_inspections),
            rejected_rate_percent=_round_percent(rejected_count, total_inspections),
            sold_invoices_count=sold_invoices_count,
            total_revenue=total_revenue,
            average_order_value=average_order_value,
            total_replacement_cost=total_replacement_cost,
            low_stock_parts_count=low_stock_total,
            out_of_stock_parts_count=out_of_stock_total,
            open_warranty_tickets_count=open_warranty_count,
            total_warranty_tickets_in_period=period_warranty_count,
        )

        return DashboardStatsPayload(
            period=DashboardPeriodPayload(
                date_from=date_from,
                date_to=date_to,
                is_filtered=(date_from is not None or date_to is not None),
                generated_at=datetime.now(UTC).replace(tzinfo=None),
            ),
            kpi=kpi,
            status_counts=status_counts,
            status_breakdown=status_breakdown,
            grade_counts=grade_counts,
            grade_breakdown=grade_breakdown,
            criteria_group_failure_rates=criteria_group_failure_rates,
            revenue_granularity=granularity,
            revenue_series=revenue_series,
            payment_method_breakdown=payment_method_breakdown,
            low_stock_parts=low_stock_parts,
            low_stock_total=low_stock_total,
            out_of_stock_total=out_of_stock_total,
        )
