from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.exceptions import BadRequestError
from app.models.enums import InspectionResultStatus, OverallGrade

BASE_SCORE = 100
MIN_SCORE = 0
REJECTED_BELOW_SCORE = 60
GRADE_A_MIN_SCORE = 90
GRADE_B_MIN_SCORE = 75
GRADE_C_MIN_SCORE = 60
EXPECTED_BM02_CRITERIA_COUNT = 25

CRITICAL_CRITERIA_IDS: frozenset[str] = frozenset({"CK25"})
MAJOR_MODULE_CRITERIA_IDS: frozenset[str] = frozenset(
    {
        "CK04",
        "CK05",
        "CK06",
        "CK07",
        "CK12",
        "CK13",
        "CK19",
        "CK20",
        "CK22",
        "CK23",
    }
)
WARRANTY_MONTHS_BY_GRADE: dict[OverallGrade, int] = {
    OverallGrade.A: 12,
    OverallGrade.B: 6,
    OverallGrade.C: 3,
}

_TWO_DECIMAL_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class ScoringItemInput:
    """Dữ liệu chấm điểm của một hạng mục BM-02 đưa vào InspectionPricingService."""

    criteria_id: str
    result_status: InspectionResultStatus
    deducted_points: int
    is_critical: bool = False
    part_cost: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class CriterionRuleBound:
    """Biên điểm trừ hợp lệ [min_deduction, max_deduction] của một tiêu chí CK01-CK25."""

    criteria_id: str
    min_deduction: int
    max_deduction: int
    is_critical: bool = False


@dataclass(frozen=True)
class InspectionPricingResult:
    """Kết quả tổng hợp điểm, phân hạng ưu tiên và giá đề xuất theo BR-03."""

    overall_score: int
    overall_grade: OverallGrade
    raw_deducted_points: int
    restored_points: int
    effective_deducted_points: int
    total_replacement_cost: Decimal
    suggested_price: Decimal
    is_rejected: bool
    requires_refurbish: bool
    recommended_warranty_months: int | None
    effective_replacement_criteria_ids: tuple[str, ...]
    has_major_module_replacement: bool
    rejected_reasons: tuple[str, ...]


class InspectionPricingService:
    """Động cơ tính điểm, phân hạng ưu tiên (REJECTED -> A -> B -> C) & định giá BR-03."""

    @staticmethod
    def _validate_non_negative_decimal(value: Decimal, *, field_name: str, label: str) -> Decimal:
        if not value.is_finite():
            raise BadRequestError(
                f"{label} phải là số hợp lệ",
                errors=[
                    {
                        "field": field_name,
                        "message": f"{label} không hợp lệ",
                        "type": "invalid_decimal",
                    }
                ],
            )
        if value < Decimal("0"):
            raise BadRequestError(
                f"{label} không được nhỏ hơn 0",
                errors=[
                    {
                        "field": field_name,
                        "message": f"{label} phải >= 0",
                        "type": "negative_decimal_not_allowed",
                    }
                ],
            )
        return value

    @classmethod
    def validate_bm02_items(
        cls,
        items: Sequence[ScoringItemInput],
        *,
        criteria_rules: Mapping[str, CriterionRuleBound] | None = None,
        require_all_criteria: bool = False,
    ) -> None:
        """Kiểm tra tính hợp lệ danh sách hạng mục kiểm định (và đủ 25/25 CK01-CK25 nếu bật)."""
        seen_ids: set[str] = set()
        for item in items:
            cleaned_id = item.criteria_id.strip().upper()
            if not cleaned_id:
                raise BadRequestError(
                    "Mã tiêu chí BM-02 không được để trống",
                    errors=[
                        {
                            "field": "details",
                            "message": "Thiếu criteria_id hợp lệ",
                            "type": "invalid_criteria_id",
                        }
                    ],
                )
            if cleaned_id in seen_ids:
                raise BadRequestError(
                    f"Tiêu chí '{cleaned_id}' bị gửi trùng lặp trong phiếu kiểm định",
                    errors=[
                        {
                            "field": "details",
                            "message": f"Trùng criteria_id '{cleaned_id}'",
                            "type": "duplicate_criteria_id",
                        }
                    ],
                )
            seen_ids.add(cleaned_id)

            if item.deducted_points < 0:
                raise BadRequestError(
                    f"Điểm trừ của tiêu chí '{cleaned_id}' không được âm",
                    errors=[
                        {
                            "field": "deducted_points",
                            "message": "deducted_points phải >= 0",
                            "type": "negative_deducted_points",
                        }
                    ],
                )
            if item.result_status == InspectionResultStatus.PASS and item.deducted_points != 0:
                raise BadRequestError(
                    f"Hạng mục '{cleaned_id}' ở trạng thái PASS phải có điểm trừ bằng 0",
                    errors=[
                        {
                            "field": "deducted_points",
                            "message": "Trạng thái PASS chỉ chấp nhận deducted_points = 0",
                            "type": "pass_cannot_deduct_points",
                        }
                    ],
                )

            cls._validate_non_negative_decimal(
                item.part_cost,
                field_name="part_cost",
                label=f"Chi phí linh kiện của '{cleaned_id}'",
            )

            if criteria_rules is not None:
                rule = criteria_rules.get(cleaned_id)
                if rule is None:
                    raise BadRequestError(
                        f"Không tìm thấy tiêu chí '{cleaned_id}' trong danh mục BM-02",
                        errors=[
                            {
                                "field": "criteria_id",
                                "message": f"Tiêu chí '{cleaned_id}' không hợp lệ",
                                "type": "unknown_criteria_id",
                            }
                        ],
                    )
                if item.result_status in (
                    InspectionResultStatus.DEGRADED,
                    InspectionResultStatus.FAIL_REPLACE,
                ) and not (rule.min_deduction <= item.deducted_points <= rule.max_deduction):
                    raise BadRequestError(
                        f"Điểm trừ của tiêu chí '{cleaned_id}' ({item.deducted_points}) phải nằm "
                        f"trong khung [{rule.min_deduction}, {rule.max_deduction}]",
                        errors=[
                            {
                                "field": "deducted_points",
                                "message": (
                                    f"{cleaned_id} chỉ cho phép trừ từ "
                                    f"{rule.min_deduction} đến {rule.max_deduction} điểm"
                                ),
                                "type": "deducted_points_out_of_range",
                            }
                        ],
                    )

        if require_all_criteria:
            if criteria_rules is not None:
                expected_ids = set(criteria_rules.keys())
                missing_ids = sorted(expected_ids - seen_ids)
                if missing_ids:
                    raise BadRequestError(
                        f"Phiếu kiểm định BM-02 chưa đủ {len(expected_ids)} hạng mục "
                        f"(còn thiếu {len(missing_ids)} mục: {', '.join(missing_ids[:5])})",
                        errors=[
                            {
                                "field": "details",
                                "message": (
                                    f"Cần gửi đủ {len(expected_ids)}/{len(expected_ids)} tiêu chí "
                                    f"(thiếu {', '.join(missing_ids)})"
                                ),
                                "type": "incomplete_bm02_checklist",
                            }
                        ],
                    )
            elif len(seen_ids) != EXPECTED_BM02_CRITERIA_COUNT:
                raise BadRequestError(
                    f"Phiếu kiểm định BM-02 bắt buộc đủ {EXPECTED_BM02_CRITERIA_COUNT} hạng mục "
                    f"(hiện nhận {len(seen_ids)})",
                    errors=[
                        {
                            "field": "details",
                            "message": "Thiếu hạng mục kiểm định BM-02 (TR-03)",
                            "type": "incomplete_bm02_checklist",
                        }
                    ],
                )

    @staticmethod
    def compute_overall_score(
        items: Sequence[ScoringItemInput],
        *,
        replaced_criteria_ids: AbstractSet[str] = frozenset(),
    ) -> tuple[int, int, int, int]:
        """Tính OverallScore = max(0, 100 - sum(deducted_points)); hoàn điểm mục đã thay."""
        normalized_replaced = {cid.strip().upper() for cid in replaced_criteria_ids}
        raw_deducted = 0
        restored_points = 0

        for item in items:
            if item.result_status == InspectionResultStatus.PASS:
                continue
            cleaned_id = item.criteria_id.strip().upper()
            raw_deducted += item.deducted_points
            if cleaned_id in normalized_replaced:
                restored_points += item.deducted_points

        effective_deducted = max(0, raw_deducted - restored_points)
        overall_score = max(MIN_SCORE, BASE_SCORE - effective_deducted)
        return overall_score, raw_deducted, restored_points, effective_deducted

    @staticmethod
    def determine_overall_grade(
        *,
        overall_score: int,
        items: Sequence[ScoringItemInput],
        replaced_criteria_ids: AbstractSet[str] = frozenset(),
        criteria_rules: Mapping[str, CriterionRuleBound] | None = None,
    ) -> tuple[OverallGrade, tuple[str, ...], bool, tuple[str, ...]]:
        """Xếp hạng theo thứ tự ưu tiên tuyệt đối: REJECTED -> A -> B -> C (BR-03)."""
        normalized_replaced = {cid.strip().upper() for cid in replaced_criteria_ids}
        fail_replace_ids = {
            item.criteria_id.strip().upper()
            for item in items
            if item.result_status == InspectionResultStatus.FAIL_REPLACE
        }
        effective_replacements = tuple(sorted(fail_replace_ids | normalized_replaced))
        has_major_module_replacement = any(
            cid in MAJOR_MODULE_CRITERIA_IDS for cid in effective_replacements
        )

        critical_failed_ids: list[str] = []
        for item in items:
            if item.result_status != InspectionResultStatus.FAIL_REPLACE:
                continue
            cleaned_id = item.criteria_id.strip().upper()
            rule_critical = (
                criteria_rules[cleaned_id].is_critical
                if criteria_rules is not None and cleaned_id in criteria_rules
                else False
            )
            if item.is_critical or rule_critical or cleaned_id in CRITICAL_CRITERIA_IDS:
                critical_failed_ids.append(cleaned_id)

        rejected_reasons: list[str] = []
        if overall_score < REJECTED_BELOW_SCORE:
            rejected_reasons.append(
                f"Tổng điểm kiểm định ({overall_score}) thấp hơn ngưỡng {REJECTED_BELOW_SCORE}"
            )
        if critical_failed_ids:
            rejected_reasons.append(
                f"Hạng mục điểm liệt {', '.join(sorted(critical_failed_ids))} ở mức FAIL_REPLACE"
            )

        if rejected_reasons:
            return (
                OverallGrade.REJECTED,
                effective_replacements,
                has_major_module_replacement,
                tuple(rejected_reasons),
            )

        if overall_score >= GRADE_A_MIN_SCORE and not effective_replacements:
            return OverallGrade.A, effective_replacements, has_major_module_replacement, ()

        if has_major_module_replacement:
            return OverallGrade.C, effective_replacements, has_major_module_replacement, ()

        if overall_score >= GRADE_B_MIN_SCORE:
            return OverallGrade.B, effective_replacements, has_major_module_replacement, ()

        return OverallGrade.C, effective_replacements, has_major_module_replacement, ()

    @classmethod
    def compute_suggested_price(
        cls,
        *,
        base_market_price: Decimal,
        overall_score: int,
        total_replacement_cost: Decimal,
    ) -> Decimal:
        """Tính SuggestedPrice = max(0, BaseMarketPrice * (OverallScore / 100) - Cost)."""
        valid_base = cls._validate_non_negative_decimal(
            base_market_price,
            field_name="base_market_price",
            label="Giá thị trường tham chiếu (BaseMarketPrice)",
        )
        valid_cost = cls._validate_non_negative_decimal(
            total_replacement_cost,
            field_name="total_replacement_cost",
            label="Tổng chi phí linh kiện thay thế",
        )
        gross_value = (valid_base * Decimal(overall_score)) / Decimal(BASE_SCORE)
        net_value = gross_value - valid_cost
        clamped = max(Decimal("0.00"), net_value)
        return clamped.quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)

    @staticmethod
    def recommended_warranty_months(grade: OverallGrade) -> int | None:
        """Trả số tháng bảo hành mặc định theo hạng (A=12, B=6, C=3, REJECTED=None)."""
        return WARRANTY_MONTHS_BY_GRADE.get(grade)

    @classmethod
    def evaluate(
        cls,
        items: Sequence[ScoringItemInput],
        *,
        base_market_price: Decimal,
        total_replacement_cost: Decimal | None = None,
        replaced_criteria_ids: AbstractSet[str] = frozenset(),
        criteria_rules: Mapping[str, CriterionRuleBound] | None = None,
        require_all_criteria: bool = False,
    ) -> InspectionPricingResult:
        """Thực thi toàn bộ công thức chấm điểm, phân hạng và định giá thu mua BR-03."""
        cls.validate_bm02_items(
            items,
            criteria_rules=criteria_rules,
            require_all_criteria=require_all_criteria,
        )

        if total_replacement_cost is None:
            resolved_cost = sum(
                (
                    item.part_cost
                    for item in items
                    if item.result_status == InspectionResultStatus.FAIL_REPLACE
                ),
                Decimal("0.00"),
            ).quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)
        else:
            resolved_cost = cls._validate_non_negative_decimal(
                total_replacement_cost,
                field_name="total_replacement_cost",
                label="Tổng chi phí linh kiện thay thế",
            ).quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)

        overall_score, raw_deducted, restored_points, effective_deducted = (
            cls.compute_overall_score(
                items,
                replaced_criteria_ids=replaced_criteria_ids,
            )
        )
        grade, effective_replacements, has_major_module, rejected_reasons = (
            cls.determine_overall_grade(
                overall_score=overall_score,
                items=items,
                replaced_criteria_ids=replaced_criteria_ids,
                criteria_rules=criteria_rules,
            )
        )
        suggested_price = cls.compute_suggested_price(
            base_market_price=base_market_price,
            overall_score=overall_score,
            total_replacement_cost=resolved_cost,
        )
        normalized_replaced = {cid.strip().upper() for cid in replaced_criteria_ids}
        pending_fail_replace = {
            item.criteria_id.strip().upper()
            for item in items
            if item.result_status == InspectionResultStatus.FAIL_REPLACE
        } - normalized_replaced
        is_rejected = grade == OverallGrade.REJECTED
        requires_refurbish = (not is_rejected) and bool(pending_fail_replace)

        return InspectionPricingResult(
            overall_score=overall_score,
            overall_grade=grade,
            raw_deducted_points=raw_deducted,
            restored_points=restored_points,
            effective_deducted_points=effective_deducted,
            total_replacement_cost=resolved_cost,
            suggested_price=suggested_price,
            is_rejected=is_rejected,
            requires_refurbish=requires_refurbish,
            recommended_warranty_months=cls.recommended_warranty_months(grade),
            effective_replacement_criteria_ids=effective_replacements,
            has_major_module_replacement=has_major_module,
            rejected_reasons=rejected_reasons,
        )
