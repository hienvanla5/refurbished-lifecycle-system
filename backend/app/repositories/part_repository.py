from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    AuditLog,
    Device,
    DeviceModel,
    PartCompatibility,
    ReplacementHistory,
    SparePart,
)


class PartRepository:
    """Repository SQLAlchemy cho kho linh kiện, tương thích và tra cứu thay theo IMEI."""

    @staticmethod
    def _escape_like_keyword(keyword: str) -> str:
        return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def get_part_by_id(
        session: Session,
        part_id: str,
        *,
        with_compatibilities: bool = False,
    ) -> SparePart | None:
        if not with_compatibilities:
            return session.get(SparePart, part_id)
        stmt = (
            select(SparePart)
            .options(
                selectinload(SparePart.compatibilities).joinedload(PartCompatibility.device_model)
            )
            .where(SparePart.part_id == part_id)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_part_for_update(session: Session, part_id: str) -> SparePart | None:
        """Khóa hàng linh kiện bằng SELECT ... FOR UPDATE trước khi sửa giá/tồn kho."""
        stmt = (
            select(SparePart)
            .where(SparePart.part_id == part_id)
            .with_for_update(of=SparePart)
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_part_by_code(
        session: Session,
        part_code: str,
        *,
        exclude_part_id: str | None = None,
    ) -> SparePart | None:
        stmt = select(SparePart).where(SparePart.part_code == part_code)
        if exclude_part_id is not None:
            stmt = stmt.where(SparePart.part_id != exclude_part_id)
        return session.scalar(stmt)

    @staticmethod
    def get_models_by_ids(session: Session, model_ids: list[str]) -> dict[str, DeviceModel]:
        if not model_ids:
            return {}
        stmt = select(DeviceModel).where(DeviceModel.model_id.in_(model_ids))
        models = session.scalars(stmt).all()
        return {model.model_id: model for model in models}

    @classmethod
    def list_parts(
        cls,
        session: Session,
        *,
        model_id: str | None = None,
        category: str | None = None,
        low_stock_only: bool = False,
        out_of_stock_only: bool = False,
        in_stock_only: bool = False,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SparePart], int]:
        """Truy vấn danh sách linh kiện phân trang, lọc tương thích model_id & cảnh báo tồn."""
        conditions = []
        if category is not None and category.strip():
            conditions.append(SparePart.category == category.strip().upper())
        if low_stock_only:
            conditions.append(SparePart.stock_quantity <= SparePart.min_stock_threshold)
        if out_of_stock_only:
            conditions.append(SparePart.stock_quantity == 0)
        if in_stock_only:
            conditions.append(SparePart.stock_quantity > 0)
        if search is not None and search.strip():
            pattern = f"%{cls._escape_like_keyword(search.strip())}%"
            conditions.append(
                or_(
                    SparePart.part_code.ilike(pattern, escape="\\"),
                    SparePart.part_name.ilike(pattern, escape="\\"),
                )
            )

        count_stmt = select(func.count(func.distinct(SparePart.part_id))).select_from(SparePart)
        if model_id is not None and model_id.strip():
            normalized_model_id = model_id.strip()
            count_stmt = count_stmt.join(
                PartCompatibility,
                PartCompatibility.part_id == SparePart.part_id,
            )
            conditions.append(PartCompatibility.model_id == normalized_model_id)
        else:
            normalized_model_id = None

        if conditions:
            count_stmt = count_stmt.where(*conditions)

        total = int(session.scalar(count_stmt) or 0)
        if total == 0:
            return [], 0

        stmt = select(SparePart).options(
            selectinload(SparePart.compatibilities).joinedload(PartCompatibility.device_model)
        )
        if normalized_model_id is not None:
            stmt = stmt.join(
                PartCompatibility,
                PartCompatibility.part_id == SparePart.part_id,
            )

        if conditions:
            stmt = stmt.where(*conditions)

        if normalized_model_id is not None:
            in_stock_priority = case((SparePart.stock_quantity > 0, 0), else_=1)
            stmt = stmt.order_by(
                in_stock_priority.asc(),
                SparePart.part_code.asc(),
                SparePart.part_id.asc(),
            )
        else:
            stmt = stmt.order_by(SparePart.part_code.asc(), SparePart.part_id.asc())

        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        parts = list(session.scalars(stmt).unique().all())
        return parts, total

    @classmethod
    def search_compatible_spare_parts(
        cls,
        session: Session,
        *,
        model_id: str,
        category: str | None = None,
        keyword: str | None = None,
        limit: int = 10,
    ) -> list[tuple[SparePart, str | None]]:
        """Truy vấn linh kiện tương thích dòng máy qua idx_part_compat_model (AI-008).

        JOIN `spare_parts` với `part_compatibilities` theo `model_id`, hỗ trợ lọc
        `category` và `keyword` (tìm an toàn trên `part_code`, `part_name`, `technical_note`),
        luôn sắp xếp linh kiện còn hàng (`stock_quantity > 0`) lên đầu.
        """
        normalized_model_id = model_id.strip()
        if not normalized_model_id:
            return []

        safe_limit = max(1, min(int(limit), 50))
        stmt = (
            select(SparePart, PartCompatibility.technical_note)
            .join(PartCompatibility, PartCompatibility.part_id == SparePart.part_id)
            .where(PartCompatibility.model_id == normalized_model_id)
        )

        if category is not None and category.strip():
            stmt = stmt.where(SparePart.category == category.strip().upper())

        if keyword is not None and keyword.strip():
            tokens = [token for token in keyword.strip().split() if token][:6]
            for token in tokens:
                escaped = cls._escape_like_keyword(token)
                pattern = f"%{escaped}%"
                stmt = stmt.where(
                    or_(
                        SparePart.part_code.ilike(pattern, escape="\\"),
                        SparePart.part_name.ilike(pattern, escape="\\"),
                        PartCompatibility.technical_note.ilike(pattern, escape="\\"),
                    )
                )

        in_stock_priority = case((SparePart.stock_quantity > 0, 1), else_=0)
        stmt = (
            stmt.order_by(
                in_stock_priority.desc(),
                SparePart.stock_quantity.desc(),
                SparePart.part_code.asc(),
                SparePart.part_id.asc(),
            )
            .limit(safe_limit)
        )
        rows = session.execute(stmt).all()
        return [(part, technical_note) for part, technical_note in rows]

    @staticmethod
    def count_stock_alerts(session: Session) -> tuple[int, int]:
        """Đếm số linh kiện dưới/bằng ngưỡng cảnh báo và số linh kiện hết hàng toàn kho."""
        low_stock_stmt = (
            select(func.count())
            .select_from(SparePart)
            .where(SparePart.stock_quantity <= SparePart.min_stock_threshold)
        )
        out_of_stock_stmt = (
            select(func.count())
            .select_from(SparePart)
            .where(SparePart.stock_quantity == 0)
        )
        low_stock_count = int(session.scalar(low_stock_stmt) or 0)
        out_of_stock_count = int(session.scalar(out_of_stock_stmt) or 0)
        return low_stock_count, out_of_stock_count

    @staticmethod
    def add_part(session: Session, part: SparePart) -> SparePart:
        session.add(part)
        return part

    @staticmethod
    def add_compatibilities(
        session: Session,
        compatibilities: list[PartCompatibility],
    ) -> list[PartCompatibility]:
        session.add_all(compatibilities)
        return compatibilities

    @staticmethod
    def add_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
        session.add(audit_log)
        return audit_log

    @staticmethod
    def list_compatibilities(session: Session, part_id: str) -> list[PartCompatibility]:
        """Lấy danh sách dòng máy tương thích của linh kiện, sắp xếp ổn định theo dòng máy."""
        stmt = (
            select(PartCompatibility)
            .join(DeviceModel, PartCompatibility.model_id == DeviceModel.model_id)
            .options(joinedload(PartCompatibility.device_model))
            .where(PartCompatibility.part_id == part_id)
            .order_by(
                DeviceModel.brand.asc(),
                DeviceModel.model_name.asc(),
                DeviceModel.storage_capacity.asc(),
                PartCompatibility.compatibility_id.asc(),
            )
        )
        return list(session.scalars(stmt).all())

    @staticmethod
    def get_existing_compatible_model_ids(
        session: Session,
        *,
        part_id: str,
        model_ids: list[str],
    ) -> set[str]:
        if not model_ids:
            return set()
        stmt = select(PartCompatibility.model_id).where(
            PartCompatibility.part_id == part_id,
            PartCompatibility.model_id.in_(model_ids),
        )
        return set(session.scalars(stmt).all())

    @staticmethod
    def get_compatibility_for_delete(
        session: Session,
        *,
        part_id: str,
        model_id: str | None = None,
        compatibility_id: str | None = None,
    ) -> PartCompatibility | None:
        stmt = select(PartCompatibility).where(PartCompatibility.part_id == part_id)
        if compatibility_id is not None:
            stmt = stmt.where(PartCompatibility.compatibility_id == compatibility_id)
        if model_id is not None:
            stmt = stmt.where(PartCompatibility.model_id == model_id)
        return session.scalar(stmt)

    @staticmethod
    def delete_compatibility(session: Session, compatibility: PartCompatibility) -> None:
        session.delete(compatibility)

    @staticmethod
    def list_devices_by_imei(session: Session, imei: str) -> list[Device]:
        """Tìm tất cả hồ sơ thiết bị mang IMEI 1 hoặc IMEI 2 (hỗ trợ cả máy thu mua lại BR-01)."""
        stmt = (
            select(Device)
            .options(joinedload(Device.device_model))
            .where(or_(Device.imei_1 == imei, Device.imei_2 == imei))
            .order_by(Device.created_at.desc(), Device.device_id.desc())
        )
        return list(session.scalars(stmt).unique().all())

    @staticmethod
    def list_replacements_by_device_ids(
        session: Session,
        device_ids: list[str],
    ) -> list[ReplacementHistory]:
        """Lấy lịch sử thay linh kiện theo device_ids (tận dụng idx_replacement_device)."""
        if not device_ids:
            return []
        stmt = (
            select(ReplacementHistory)
            .options(
                joinedload(ReplacementHistory.device),
                joinedload(ReplacementHistory.spare_part),
                joinedload(ReplacementHistory.approver),
                joinedload(ReplacementHistory.replacer),
            )
            .where(ReplacementHistory.device_id.in_(device_ids))
            .order_by(
                ReplacementHistory.replaced_at.desc(),
                ReplacementHistory.replacement_id.desc(),
            )
        )
        return list(session.scalars(stmt).unique().all())
