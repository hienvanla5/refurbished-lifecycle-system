from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import (
    Device,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    ReplacementHistory,
    SalesInvoice,
    SparePart,
    WarrantyTicket,
    WarrantyTicketStatus,
)

OPEN_WARRANTY_STATUSES: tuple[str, ...] = (
    WarrantyTicketStatus.RECEIVED.value,
    WarrantyTicketStatus.DIAGNOSING.value,
    WarrantyTicketStatus.REPAIRING.value,
)

DEFECT_RESULT_STATUSES: tuple[str, ...] = (
    InspectionResultStatus.DEGRADED.value,
    InspectionResultStatus.FAIL_REPLACE.value,
)


def _date_range_conditions(
    column: Any,
    *,
    start_dt: datetime | None,
    end_dt_exclusive: datetime | None,
) -> list[Any]:
    conditions: list[Any] = []
    if start_dt is not None:
        conditions.append(column >= start_dt)
    if end_dt_exclusive is not None:
        conditions.append(column < end_dt_exclusive)
    return conditions


class DashboardRepository:
    """Tầng Repository tổng hợp chỉ số KPI, biểu đồ và cảnh báo tồn kho cho FR-12 (BE-031)."""

    @staticmethod
    def get_device_status_counts(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> dict[str, int]:
        stmt = select(Device.status, func.count(Device.device_id)).group_by(Device.status)
        conditions = _date_range_conditions(
            Device.created_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        rows = db.execute(stmt).all()
        return {str(status_key): int(count) for status_key, count in rows}

    @staticmethod
    def get_inspection_grade_stats(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> list[tuple[str, int, float | None]]:
        stmt = select(
            InspectionRecord.overall_grade,
            func.count(InspectionRecord.record_id),
            func.avg(InspectionRecord.overall_score),
        ).group_by(InspectionRecord.overall_grade)
        conditions = _date_range_conditions(
            InspectionRecord.created_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        rows = db.execute(stmt).all()
        return [
            (str(grade), int(count), float(avg_score) if avg_score is not None else None)
            for grade, count, avg_score in rows
        ]

    @staticmethod
    def get_inspection_overall_summary(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> tuple[int, float | None]:
        stmt = select(
            func.count(InspectionRecord.record_id),
            func.avg(InspectionRecord.overall_score),
        )
        conditions = _date_range_conditions(
            InspectionRecord.created_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        total_count, avg_score = db.execute(stmt).one()
        return int(total_count or 0), (float(avg_score) if avg_score is not None else None)

    @staticmethod
    def get_criteria_groups_catalog(db: Session) -> list[tuple[str, int]]:
        """Lấy toàn bộ các nhóm hạng mục BM-02 theo đúng thứ tự display_order."""
        stmt = (
            select(
                InspectionCriterion.group_name,
                func.count(InspectionCriterion.criteria_id),
            )
            .group_by(InspectionCriterion.group_name)
            .order_by(func.min(InspectionCriterion.display_order).asc())
        )
        rows = db.execute(stmt).all()
        return [(str(group_name), int(criteria_count)) for group_name, criteria_count in rows]

    @staticmethod
    def get_criteria_group_failure_aggregates(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Tổng hợp lượt đánh giá và tỷ lệ lỗi trên từng nhóm hạng mục BM-02."""
        pass_case = case(
            (InspectionDetail.result_status == InspectionResultStatus.PASS.value, 1),
            else_=0,
        )
        degraded_case = case(
            (InspectionDetail.result_status == InspectionResultStatus.DEGRADED.value, 1),
            else_=0,
        )
        fail_replace_case = case(
            (InspectionDetail.result_status == InspectionResultStatus.FAIL_REPLACE.value, 1),
            else_=0,
        )
        defect_record_case = case(
            (
                InspectionDetail.result_status.in_(DEFECT_RESULT_STATUSES),
                InspectionDetail.record_id,
            ),
            else_=None,
        )
        defect_deducted_case = case(
            (
                InspectionDetail.result_status.in_(DEFECT_RESULT_STATUSES),
                InspectionDetail.deducted_points,
            ),
            else_=0,
        )

        stmt = (
            select(
                InspectionCriterion.group_name,
                func.count(InspectionDetail.detail_id).label("total_checks"),
                func.coalesce(func.sum(pass_case), 0).label("pass_count"),
                func.coalesce(func.sum(degraded_case), 0).label("degraded_count"),
                func.coalesce(func.sum(fail_replace_case), 0).label("fail_replace_count"),
                func.count(func.distinct(defect_record_case)).label("affected_records_count"),
                func.coalesce(func.sum(defect_deducted_case), 0).label("defect_deducted_sum"),
            )
            .join(
                InspectionCriterion,
                InspectionDetail.criteria_id == InspectionCriterion.criteria_id,
            )
            .join(
                InspectionRecord,
                InspectionDetail.record_id == InspectionRecord.record_id,
            )
            .group_by(InspectionCriterion.group_name)
        )
        conditions = _date_range_conditions(
            InspectionRecord.created_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)

        rows = db.execute(stmt).all()
        result: dict[str, dict[str, Any]] = {}
        for row in rows:
            result[str(row.group_name)] = {
                "total_checks": int(row.total_checks or 0),
                "pass_count": int(row.pass_count or 0),
                "degraded_count": int(row.degraded_count or 0),
                "fail_replace_count": int(row.fail_replace_count or 0),
                "affected_records_count": int(row.affected_records_count or 0),
                "defect_deducted_sum": int(row.defect_deducted_sum or 0),
            }
        return result

    @staticmethod
    def get_sales_summary(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> tuple[int, Decimal, datetime | None, datetime | None]:
        stmt = select(
            func.count(SalesInvoice.invoice_id),
            func.coalesce(func.sum(SalesInvoice.sale_price), Decimal("0.00")),
            func.min(SalesInvoice.sold_at),
            func.max(SalesInvoice.sold_at),
        )
        conditions = _date_range_conditions(
            SalesInvoice.sold_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        count_val, revenue_val, min_sold_at, max_sold_at = db.execute(stmt).one()
        return (
            int(count_val or 0),
            Decimal(revenue_val or Decimal("0.00")),
            min_sold_at,
            max_sold_at,
        )

    @staticmethod
    def get_sales_revenue_series(
        db: Session,
        *,
        granularity: Literal["day", "month"],
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> list[tuple[datetime, int, Decimal]]:
        bucket_expr = func.date_trunc(granularity, SalesInvoice.sold_at)
        stmt = (
            select(
                bucket_expr.label("bucket"),
                func.count(SalesInvoice.invoice_id).label("invoices_count"),
                func.coalesce(func.sum(SalesInvoice.sale_price), Decimal("0.00")).label("revenue"),
            )
            .group_by(bucket_expr)
            .order_by(bucket_expr.asc())
        )
        conditions = _date_range_conditions(
            SalesInvoice.sold_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)

        rows = db.execute(stmt).all()
        return [
            (row.bucket, int(row.invoices_count or 0), Decimal(row.revenue or Decimal("0.00")))
            for row in rows
            if row.bucket is not None
        ]

    @staticmethod
    def get_payment_method_breakdown(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> dict[str, tuple[int, Decimal]]:
        stmt = select(
            SalesInvoice.payment_method,
            func.count(SalesInvoice.invoice_id),
            func.coalesce(func.sum(SalesInvoice.sale_price), Decimal("0.00")),
        ).group_by(SalesInvoice.payment_method)
        conditions = _date_range_conditions(
            SalesInvoice.sold_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        rows = db.execute(stmt).all()
        return {
            str(method): (int(count or 0), Decimal(revenue or Decimal("0.00")))
            for method, count, revenue in rows
        }

    @staticmethod
    def get_total_replacement_cost(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> Decimal:
        stmt = select(
            func.coalesce(
                func.sum(ReplacementHistory.unit_cost_snapshot * ReplacementHistory.quantity),
                Decimal("0.00"),
            )
        )
        conditions = _date_range_conditions(
            ReplacementHistory.replaced_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            stmt = stmt.where(*conditions)
        total = db.scalar(stmt)
        return Decimal(total or Decimal("0.00"))

    @staticmethod
    def get_warranty_counts(
        db: Session,
        *,
        start_dt: datetime | None = None,
        end_dt_exclusive: datetime | None = None,
    ) -> tuple[int, int]:
        """Trả về (open_warranty_tickets_current, total_warranty_tickets_in_period)."""
        open_stmt = select(func.count(WarrantyTicket.ticket_id)).where(
            WarrantyTicket.ticket_status.in_(OPEN_WARRANTY_STATUSES)
        )
        open_count = int(db.scalar(open_stmt) or 0)

        period_stmt = select(func.count(WarrantyTicket.ticket_id))
        conditions = _date_range_conditions(
            WarrantyTicket.created_at,
            start_dt=start_dt,
            end_dt_exclusive=end_dt_exclusive,
        )
        if conditions:
            period_stmt = period_stmt.where(*conditions)
        period_count = int(db.scalar(period_stmt) or 0)
        return open_count, period_count

    @staticmethod
    def get_low_stock_parts(
        db: Session,
        *,
        limit: int = 20,
    ) -> tuple[list[SparePart], int, int]:
        """Truy vấn linh kiện dưới ngưỡng tồn kho tận dụng Partial Index idx_spare_parts_low_stock.

        Điều kiện `SparePart.stock_quantity <= SparePart.min_stock_threshold` khớp chính xác
        biểu thức `WHERE stock_quantity <= min_stock_threshold` của chỉ mục bán phần.
        """
        low_stock_cond = SparePart.stock_quantity <= SparePart.min_stock_threshold

        counts_stmt = select(
            func.count(SparePart.part_id),
            func.coalesce(
                func.sum(case((SparePart.stock_quantity == 0, 1), else_=0)),
                0,
            ),
        ).where(low_stock_cond)
        low_total, out_total = db.execute(counts_stmt).one()

        list_stmt = (
            select(SparePart)
            .where(low_stock_cond)
            .order_by(
                SparePart.stock_quantity.asc(),
                (SparePart.min_stock_threshold - SparePart.stock_quantity).desc(),
                SparePart.part_code.asc(),
            )
            .limit(limit)
        )
        parts = list(db.scalars(list_stmt).all())
        return parts, int(low_total or 0), int(out_total or 0)
