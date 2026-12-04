import json
from decimal import Decimal
from typing import Any

import pytest

from app.core.config import BACKEND_DIR
from app.core.exceptions import BadRequestError
from app.models.enums import InspectionResultStatus, OverallGrade
from app.services import (
    CriterionRuleBound,
    InspectionPricingService,
    ScoringItemInput,
)
from app.services.inspection_pricing_service import (
    BASE_SCORE,
    GRADE_A_MIN_SCORE,
    GRADE_B_MIN_SCORE,
    GRADE_C_MIN_SCORE,
    MIN_SCORE,
    REJECTED_BELOW_SCORE,
    WARRANTY_MONTHS_BY_GRADE,
)

REPO_ROOT = BACKEND_DIR.parent
CHECKLIST_PATH = REPO_ROOT / "docs" / "specs" / "05-checklist-bm02.json"
VECTORS_PATH = REPO_ROOT / "docs" / "specs" / "scoring_test_vectors.json"


def _load_checklist_rules() -> dict[str, CriterionRuleBound]:
    raw = json.loads(CHECKLIST_PATH.read_text(encoding="utf-8"))
    criteria = raw.get("criteria", raw)
    return {
        item["criteria_id"]: CriterionRuleBound(
            criteria_id=item["criteria_id"],
            min_deduction=int(item["min_deduction"]),
            max_deduction=int(item["max_deduction"]),
            is_critical=bool(item.get("is_critical", False)),
        )
        for item in criteria
    }


def _load_vectors_spec() -> dict[str, Any]:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def _expand_to_full_25_criteria(
    non_pass_items: list[dict[str, Any]],
    rules: dict[str, CriterionRuleBound],
) -> list[ScoringItemInput]:
    by_id = {
        item["criteria_id"]: ScoringItemInput(
            criteria_id=item["criteria_id"],
            result_status=InspectionResultStatus(item["result_status"]),
            deducted_points=int(item["deducted_points"]),
            is_critical=rules[item["criteria_id"]].is_critical,
        )
        for item in non_pass_items
    }
    full_list: list[ScoringItemInput] = []
    for cid in sorted(rules.keys()):
        if cid in by_id:
            full_list.append(by_id[cid])
        else:
            full_list.append(
                ScoringItemInput(
                    criteria_id=cid,
                    result_status=InspectionResultStatus.PASS,
                    deducted_points=0,
                    is_critical=rules[cid].is_critical,
                )
            )
    return full_list


def test_be_019_scoring_test_vectors_spec_matches_bm02_catalog() -> None:
    """BE-019: File scoring_test_vectors.json khớp quy tắc & khung điểm 05-checklist-bm02."""
    checklist_raw = json.loads(CHECKLIST_PATH.read_text(encoding="utf-8"))
    rules_map = _load_checklist_rules()
    vectors_spec = _load_vectors_spec()

    assert len(rules_map) == 25
    spec_rules = vectors_spec["rules"]
    assert spec_rules["base_score"] == BASE_SCORE == checklist_raw["scoring_rules"]["base_score"]
    assert spec_rules["min_score"] == MIN_SCORE == checklist_raw["scoring_rules"]["min_score"]
    assert spec_rules["priority_order"] == ["REJECTED", "A", "B", "C"]
    assert spec_rules["rejected_below_score"] == REJECTED_BELOW_SCORE
    assert spec_rules["grade_a_min_score"] == GRADE_A_MIN_SCORE
    assert spec_rules["grade_b_min_score"] == GRADE_B_MIN_SCORE
    assert spec_rules["grade_c_min_score"] == GRADE_C_MIN_SCORE
    assert spec_rules["warranty_months_by_grade"] == {
        grade.value: months for grade, months in WARRANTY_MONTHS_BY_GRADE.items()
    }

    vectors = vectors_spec["vectors"]
    assert len(vectors) >= 15
    vector_ids = [v["vector_id"] for v in vectors]
    assert len(vector_ids) == len(set(vector_ids))

    for vector in vectors:
        for item in vector["non_pass_items"]:
            cid = item["criteria_id"]
            assert cid in rules_map
            rule = rules_map[cid]
            assert item["result_status"] in ("DEGRADED", "FAIL_REPLACE")
            assert rule.min_deduction <= int(item["deducted_points"]) <= rule.max_deduction


def test_rdl_05_us_001_tc_01_shared_vectors_score_grade_and_suggested_price() -> None:
    """RDL-05-US-001-TC-01: Chạy toàn bộ bộ vector scoring_test_vectors.json (khớp AC & Kotlin)."""
    rules_map = _load_checklist_rules()
    vectors = _load_vectors_spec()["vectors"]

    for vector in vectors:
        compact_items = [
            ScoringItemInput(
                criteria_id=item["criteria_id"],
                result_status=InspectionResultStatus(item["result_status"]),
                deducted_points=int(item["deducted_points"]),
                is_critical=rules_map[item["criteria_id"]].is_critical,
            )
            for item in vector["non_pass_items"]
        ]
        full_25_items = _expand_to_full_25_criteria(vector["non_pass_items"], rules_map)

        base_price = Decimal(vector["base_market_price"])
        replacement_cost = Decimal(vector["total_replacement_cost"])
        replaced_ids = set(vector["replaced_criteria_ids"])

        # Kiểm chứng cả hai chế độ gọi: danh sách rút gọn (live preview) & đủ 25/25 BM-02 (BE)
        compact_res = InspectionPricingService.evaluate(
            compact_items,
            base_market_price=base_price,
            total_replacement_cost=replacement_cost,
            replaced_criteria_ids=replaced_ids,
        )
        strict_res = InspectionPricingService.evaluate(
            full_25_items,
            base_market_price=base_price,
            total_replacement_cost=replacement_cost,
            replaced_criteria_ids=replaced_ids,
            criteria_rules=rules_map,
            require_all_criteria=True,
        )
        assert compact_res == strict_res, (
            f"Mismatch between compact/strict on {vector['vector_id']}"
        )

        expected = vector["expected"]
        assert strict_res.overall_score == expected["overall_score"], vector["vector_id"]
        assert strict_res.overall_grade == OverallGrade(expected["overall_grade"]), (
            vector["vector_id"]
        )
        assert strict_res.total_replacement_cost == Decimal(expected["total_replacement_cost"]), (
            vector["vector_id"]
        )
        assert strict_res.suggested_price == Decimal(expected["suggested_price"]), (
            vector["vector_id"]
        )
        assert strict_res.is_rejected is expected["is_rejected"], vector["vector_id"]
        assert (
            strict_res.recommended_warranty_months == expected["recommended_warranty_months"]
        ), vector["vector_id"]


def test_rdl_05_us_001_tc_02_priority_order_and_validation_boundaries() -> None:
    """RDL-05-US-001-TC-02: Thứ tự ưu tiên REJECTED->A->B->C, refurbish & validate BM-02."""
    rules_map = _load_checklist_rules()

    # 1. Tự cộng part_cost từ các mục FAIL_REPLACE nếu không truyền total_replacement_cost
    initial_items = _expand_to_full_25_criteria(
        [
            {"criteria_id": "CK01", "result_status": "DEGRADED", "deducted_points": 4},
            {"criteria_id": "CK08", "result_status": "FAIL_REPLACE", "deducted_points": 8},
        ],
        rules_map,
    )
    items_with_part_cost = [
        ScoringItemInput(
            criteria_id=item.criteria_id,
            result_status=item.result_status,
            deducted_points=item.deducted_points,
            is_critical=item.is_critical,
            part_cost=Decimal("650000.00") if item.criteria_id == "CK08" else Decimal("0.00"),
        )
        for item in initial_items
    ]
    before_refurbish = InspectionPricingService.evaluate(
        items_with_part_cost,
        base_market_price=Decimal("15000000.00"),
        criteria_rules=rules_map,
        require_all_criteria=True,
    )
    assert before_refurbish.overall_score == 88
    assert before_refurbish.overall_grade == OverallGrade.B
    assert before_refurbish.total_replacement_cost == Decimal("650000.00")
    assert before_refurbish.suggested_price == Decimal("12550000.00")
    assert before_refurbish.requires_refurbish is True

    # Sau complete-refurbish Pin CK08 -> hoàn 8đ lên 96 nhưng vẫn giữ Hạng B
    after_refurbish = InspectionPricingService.evaluate(
        items_with_part_cost,
        base_market_price=Decimal("15000000.00"),
        replaced_criteria_ids={"CK08"},
        criteria_rules=rules_map,
        require_all_criteria=True,
    )
    assert after_refurbish.overall_score == 96
    assert after_refurbish.overall_grade == OverallGrade.B
    assert after_refurbish.requires_refurbish is False

    # 2. Thay mô-đun chức năng chính (Camera CK12 / Cảm biến CK19 / Màn hình CK04) -> Hạng C
    for major_cid, pts in (("CK04", 10), ("CK12", 8), ("CK19", 10)):
        major_items = _expand_to_full_25_criteria(
            [{"criteria_id": major_cid, "result_status": "FAIL_REPLACE", "deducted_points": pts}],
            rules_map,
        )
        major_res = InspectionPricingService.evaluate(
            major_items,
            base_market_price=Decimal("18000000.00"),
            replaced_criteria_ids={major_cid},
            criteria_rules=rules_map,
            require_all_criteria=True,
        )
        assert major_res.overall_score == 100
        assert major_res.has_major_module_replacement is True
        assert major_res.overall_grade == OverallGrade.C

    # 3. Validate nghiêm ngặt: thiếu 25 mục, trùng criteria_id, PASS trừ điểm, ngoài khung/giá âm
    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            [ScoringItemInput("CK01", InspectionResultStatus.PASS, 0)],
            base_market_price=Decimal("15000000.00"),
            criteria_rules=rules_map,
            require_all_criteria=True,
        )

    dup_items = _expand_to_full_25_criteria([], rules_map) + [
        ScoringItemInput("CK01", InspectionResultStatus.PASS, 0)
    ]
    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            dup_items,
            base_market_price=Decimal("15000000.00"),
            criteria_rules=rules_map,
            require_all_criteria=True,
        )

    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            [ScoringItemInput("CK01", InspectionResultStatus.PASS, 2)],
            base_market_price=Decimal("15000000.00"),
            criteria_rules=rules_map,
        )

    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            [ScoringItemInput("CK08", InspectionResultStatus.FAIL_REPLACE, 99)],
            base_market_price=Decimal("15000000.00"),
            criteria_rules=rules_map,
        )

    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            [ScoringItemInput("CK01", InspectionResultStatus.PASS, 0)],
            base_market_price=Decimal("-1000.00"),
        )

    with pytest.raises(BadRequestError):
        InspectionPricingService.evaluate(
            [ScoringItemInput("CK01", InspectionResultStatus.PASS, 0)],
            base_market_price=Decimal("10000000.00"),
            total_replacement_cost=Decimal("-1.00"),
        )
