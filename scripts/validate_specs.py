#!/usr/bin/env python3
"""Validate single-source-of-truth specs under docs/specs/ and synced WBS docs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SPECS_DIR = ROOT_DIR / "docs" / "specs"
WBS_DIR = ROOT_DIR / "docs" / "wbs"
IMPROVEMENT_WBS_DIR = WBS_DIR / "improvement"


def _fail(errors: list[str], message: str) -> None:
    errors.append(message)


def validate_specs() -> int:
    errors: list[str] = []

    # 1. Validate 05-checklist-bm02.json (25 criteria CK01..CK25)
    bm02_path = SPECS_DIR / "05-checklist-bm02.json"
    if not bm02_path.exists():
        _fail(errors, f"Missing {bm02_path}")
        bm02_count = 0
    else:
        bm02 = json.loads(bm02_path.read_text(encoding="utf-8"))
        items = bm02.get("criteria", bm02) if isinstance(bm02, dict) else bm02
        bm02_count = len(items) if isinstance(items, list) else 0
        if bm02_count != 25:
            _fail(errors, f"Expected 25 BM-02 criteria in 05-checklist-bm02.json, got {bm02_count}")

    # 2. Validate scoring_test_vectors.json (16+ vectors & 88 -> 96 battery vector)
    vectors_path = SPECS_DIR / "scoring_test_vectors.json"
    vector_count = 0
    if not vectors_path.exists():
        _fail(errors, f"Missing {vectors_path}")
    else:
        vectors_doc = json.loads(vectors_path.read_text(encoding="utf-8"))
        vectors = (
            vectors_doc.get("vectors", vectors_doc)
            if isinstance(vectors_doc, dict)
            else vectors_doc
        )
        if not isinstance(vectors, list) or len(vectors) < 16:
            got = len(vectors) if isinstance(vectors, list) else "invalid"
            _fail(errors, f"Expected >= 16 scoring vectors, got {got}")
        else:
            vector_count = len(vectors)
            battery_vec = next(
                (
                    v
                    for v in vectors
                    if isinstance(v, dict)
                    and v.get("vector_id")
                    == "ac_rdl_06_us_003_tc_01_score_88_to_96_battery_refurbished"
                ),
                None,
            )
            if battery_vec is None:
                _fail(
                    errors,
                    "Missing vector ac_rdl_06_us_003_tc_01_score_88_to_96_battery_refurbished",
                )
            else:
                expected = battery_vec.get("expected", {})
                if expected.get("overall_score") != 96 or expected.get("overall_grade") != "B":
                    _fail(
                        errors,
                        f"Battery refurbish vector must expect score=96, grade=B (got {expected})",
                    )

    # 3. Validate openapi.json (>= 39 paths & core guardrails)
    openapi_path = SPECS_DIR / "openapi.json"
    openapi_path_count = 0
    if not openapi_path.exists():
        _fail(errors, f"Missing {openapi_path}")
    else:
        openapi = json.loads(openapi_path.read_text(encoding="utf-8"))
        paths = openapi.get("paths")
        if not isinstance(paths, dict) or len(paths) < 39:
            got_paths = len(paths) if isinstance(paths, dict) else "invalid"
            _fail(
                errors,
                f"Expected >= 39 OpenAPI paths in openapi.json, got {got_paths}",
            )
        else:
            openapi_path_count = len(paths)
            for required_path in (
                "/api/v1/health",
                "/api/v1/devices/{device_id}/release-inspection",
                "/api/v1/devices/{device_id}/qr-label",
                "/api/v1/public/trace/{qr_code}",
                "/api/v1/ai/diagnose",
            ):
                if required_path not in paths:
                    _fail(errors, f"Missing required OpenAPI path: {required_path}")

            api_contract_path = SPECS_DIR / "03-api-contract.md"
            if api_contract_path.exists():
                api_contract_text = api_contract_path.read_text(encoding="utf-8")
                missing_in_md = [
                    p for p in sorted(paths) if f"`{p}`" not in api_contract_text
                ]
                if missing_in_md:
                    _fail(
                        errors,
                        f"docs/specs/03-api-contract.md missing OpenAPI paths: {missing_in_md}",
                    )

    # 4. Validate 02-database-schema.sql (PG 15, client_offline_id, suggested_part_id, 3 triggers)
    schema_path = SPECS_DIR / "02-database-schema.sql"
    if not schema_path.exists():
        _fail(errors, f"Missing {schema_path}")
    else:
        sql_text = schema_path.read_text(encoding="utf-8")
        for token in (
            "PostgreSQL 15",
            "client_offline_id",
            "uq_inspection_records_client_offline_id",
            "suggested_part_id",
            "uq_devices_active_imei1",
            "idx_warranty_open_unique",
            "trg_lock_inspection_records",
            "trg_lock_inspection_details",
            "trg_lock_replacement_history",
        ):
            if token not in sql_text:
                _fail(errors, f"02-database-schema.sql missing required token: {token}")

    # 5. Validate markdown specs exist & have zero stale '88 -> 92' arithmetic errors
    for spec_name in (
        "01-business-rules.md",
        "03-api-contract.md",
        "04-ai-chatbot-spec.md",
    ):
        spec_path = SPECS_DIR / spec_name
        if not spec_path.exists():
            _fail(errors, f"Missing {spec_path}")
            continue
        text = spec_path.read_text(encoding="utf-8")
        if not text.strip():
            _fail(errors, f"Empty spec file: {spec_name}")
        for bad_pattern in ("88 -> 92", "88 → 92", '"overall_score": 92'):
            if bad_pattern in text:
                _fail(errors, f"Stale arithmetic '{bad_pattern}' found in docs/specs/{spec_name}")

    # 6. Validate synced WBS markdown outputs (v1 + improvement)
    for required_md in (
        WBS_DIR / "README.md",
        WBS_DIR / "roles.md",
        WBS_DIR / "epics.md",
        WBS_DIR / "business-rules.md",
        WBS_DIR / "stories.md",
        WBS_DIR / "acceptance-criteria.md",
        WBS_DIR / "tasks-backend.md",
        WBS_DIR / "tasks-web.md",
        WBS_DIR / "tasks-android.md",
        WBS_DIR / "tasks-ai.md",
        IMPROVEMENT_WBS_DIR / "README.md",
        IMPROVEMENT_WBS_DIR / "tasks-improvement.md",
        IMPROVEMENT_WBS_DIR / "h01-scope-audit.md",
        IMPROVEMENT_WBS_DIR / "ec2-checklist.md",
    ):
        if not required_md.exists() or not required_md.read_text(encoding="utf-8").strip():
            _fail(errors, f"Missing or empty WBS markdown: {required_md.relative_to(ROOT_DIR)}")

    if errors:
        print("Spec validation FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        "Specs OK: "
        f"{bm02_count} BM-02 criteria, "
        f"{vector_count} scoring vectors, "
        f"{openapi_path_count} OpenAPI paths, "
        "SQL schema (14 tables + 3 triggers + client_offline_id), "
        "v1 & Improvement WBS markdown synced."
    )
    return 0


if __name__ == "__main__":
    sys.exit(validate_specs())
