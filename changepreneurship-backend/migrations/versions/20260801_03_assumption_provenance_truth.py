"""Make assumption origin and confidence claims truthful.

Revision ID: assumption_provenance_truth
Revises: notification_reminder_integrity
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import sqlalchemy as sa
from alembic import op


revision = "assumption_provenance_truth"
down_revision = "notification_reminder_integrity"
branch_labels = None
depends_on = None


_ALLOWED_TYPES = (
    "HYPOTHESIS",
    "USER_BELIEF",
    "AI_RESEARCH",
    "DESK_RESEARCH",
    "PROFESSIONAL_OPINION",
    "WEAK_SIGNAL",
    "PARTIAL_VALIDATION",
    "STRONG_VALIDATION",
    "BEHAVIORAL_EVIDENCE",
    "VERIFIED_FACT",
)
_ALLOWED_STATUSES = (
    "UNTESTED",
    "TESTED",
    "VALIDATED",
    "INVALIDATED",
)
_ALLOWED_PROVENANCES = (
    "USER",
    "TEMPLATE",
    "SYSTEM_RULE",
    "ACTION_OUTCOME",
    "EVIDENCE",
    "AI_PROVIDER",
    "LEGACY_UNKNOWN",
)
_EVIDENCE_DERIVED_TYPES = {
    "DESK_RESEARCH",
    "PROFESSIONAL_OPINION",
    "WEAK_SIGNAL",
    "PARTIAL_VALIDATION",
    "STRONG_VALIDATION",
    "BEHAVIORAL_EVIDENCE",
    "VERIFIED_FACT",
}
_TYPE_BY_STRENGTH = {
    "BELIEF": "HYPOTHESIS",
    "OPINION": "WEAK_SIGNAL",
    "AI_RESEARCH": "HYPOTHESIS",
    "DESK_RESEARCH": "DESK_RESEARCH",
    "INDIRECT": "PARTIAL_VALIDATION",
    "DIRECT": "STRONG_VALIDATION",
    "BEHAVIORAL": "BEHAVIORAL_EVIDENCE",
}
_TYPE_RANK = {value: index for index, value in enumerate((
    "HYPOTHESIS",
    "USER_BELIEF",
    "AI_RESEARCH",
    "DESK_RESEARCH",
    "WEAK_SIGNAL",
    "PROFESSIONAL_OPINION",
    "PARTIAL_VALIDATION",
    "STRONG_VALIDATION",
    "BEHAVIORAL_EVIDENCE",
    "VERIFIED_FACT",
))}


def _normalized_ids(value: Any) -> list[int]:
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        if (
            isinstance(item, int)
            and not isinstance(item, bool)
            and item > 0
            and item not in result
        ):
            result.append(item)
    return result


def _is_fresh(stale_at: datetime | None) -> bool:
    if stale_at is None:
        return True
    now = datetime.now(stale_at.tzinfo) if stale_at.tzinfo else datetime.utcnow()
    return stale_at > now


def _owned_evidence(row, evidence_by_id: dict[int, Any]) -> list[Any]:
    result = []
    for evidence_id in _normalized_ids(row.evidence_ids):
        evidence = evidence_by_id.get(evidence_id)
        if evidence is None or evidence.user_id != row.user_id:
            continue
        if evidence.venture_id not in (None, row.venture_id):
            continue
        result.append(evidence)
    return result


def _strongest_type(evidence_rows: list[Any]) -> str:
    fresh = [row for row in evidence_rows if _is_fresh(row.stale_at)]
    if any(
        bool(row.externally_validated)
        and bool(str(row.validated_by or "").strip())
        for row in fresh
    ):
        return "VERIFIED_FACT"
    return max(
        (
            _TYPE_BY_STRENGTH.get(
                str(row.strength or "").strip().upper(),
                "HYPOTHESIS",
            )
            for row in fresh
        ),
        key=lambda value: _TYPE_RANK[value],
        default="HYPOTHESIS",
    )


def _supports_validation(evidence_rows: list[Any]) -> bool:
    return any(
        _is_fresh(row.stale_at)
        and (
            str(row.strength or "").strip().upper() in {"DIRECT", "BEHAVIORAL"}
            or (
                bool(row.externally_validated)
                and bool(str(row.validated_by or "").strip())
            )
        )
        for row in evidence_rows
    )


def _is_phase2_template(*, phase, source_version, assumption_text) -> bool:
    if phase != 2:
        return False
    source = str(source_version or "").lower()
    if source.startswith("phase2_cvc_template_v1"):
        return True
    text = str(assumption_text or "").strip()
    return (
        text == "Current solutions are insufficient for this use case."
        or text == "The target user is willing to pay for a better solution."
        or (
            text.startswith("The target user (")
            and text.endswith(") experiences this problem regularly.")
        )
    )


def _is_system_rule(*, phase, source_version) -> bool:
    source = str(source_version or "").lower()
    return (
        phase in {3, 4}
        and (
            source == "ai_generated"
            or source.startswith("phase3_validation_gap_rule_v1")
            or source.startswith("phase4_blueprint_gap_rule_v1")
        )
    )


def _row_provenance(row, evidence_rows: list[Any]) -> str:
    if evidence_rows:
        return "EVIDENCE"
    if _is_phase2_template(
        phase=row.phase,
        source_version=row.source_version,
        assumption_text=row.assumption_text,
    ):
        return "TEMPLATE"
    if _is_system_rule(phase=row.phase, source_version=row.source_version):
        return "SYSTEM_RULE"
    if row.source_action_id is not None:
        return "ACTION_OUTCOME"
    return "LEGACY_UNKNOWN"


def _json_template(item: dict[str, Any]) -> bool:
    source = str(item.get("source") or item.get("source_version") or "").lower()
    if source.startswith("phase2_cvc_template_v1"):
        return True
    claim = str(item.get("claim") or item.get("assumption_text") or "").strip()
    return (
        item.get("id") in {"a1", "a2", "a3"}
        and (
            claim == "Current solutions are insufficient for this use case."
            or claim == "The target user is willing to pay for a better solution."
            or (
                claim.startswith("The target user (")
                and claim.endswith(") experiences this problem regularly.")
            )
        )
    )


def _normalize_json_item(
    raw_item: Any,
    *,
    user_id: int,
    venture_id: int,
    evidence_by_id: dict[int, Any],
) -> dict[str, Any]:
    if isinstance(raw_item, dict):
        item = dict(raw_item)
    else:
        item = {"claim": str(raw_item or "").strip()}

    legacy_type = item.pop("type", None)
    assumption_type = str(
        item.get("assumption_type") or legacy_type or "HYPOTHESIS"
    ).strip().upper()
    if assumption_type == "BELIEF":
        assumption_type = "USER_BELIEF"
    if assumption_type not in _ALLOWED_TYPES:
        assumption_type = "HYPOTHESIS"

    linked = []
    for evidence_id in _normalized_ids(item.get("evidence_ids")):
        evidence = evidence_by_id.get(evidence_id)
        if (
            evidence is not None
            and evidence.user_id == user_id
            and evidence.venture_id in (None, venture_id)
        ):
            linked.append(evidence)
    if "evidence_ids" in item:
        item["evidence_ids"] = [row.id for row in linked]

    provenance = str(item.get("provenance") or "").strip().upper()
    if provenance not in _ALLOWED_PROVENANCES:
        provenance = ""
    if assumption_type == "AI_RESEARCH":
        # A legacy JSON label is not a durable provider invocation receipt.
        assumption_type = "HYPOTHESIS"
        if provenance == "AI_PROVIDER":
            provenance = ""
    if linked:
        assumption_type = _strongest_type(linked)
        provenance = "EVIDENCE"
    elif assumption_type in _EVIDENCE_DERIVED_TYPES:
        assumption_type = "HYPOTHESIS"

    status = str(item.get("status") or "").strip().upper()
    if status:
        if status not in _ALLOWED_STATUSES:
            status = "UNTESTED"
        elif status == "VALIDATED" and not _supports_validation(linked):
            status = "TESTED" if item.get("tested") else "UNTESTED"
        item["status"] = status

    if not provenance:
        if _json_template(item):
            provenance = "TEMPLATE"
        else:
            provenance = "LEGACY_UNKNOWN"

    item["assumption_type"] = assumption_type
    item["provenance"] = provenance
    item["tested"] = bool(item.get("tested", False))
    return item


def _normalize_venture_assumptions(
    raw_assumptions: Any,
    *,
    user_id: int,
    venture_id: int,
    evidence_by_id: dict[int, Any],
) -> list[dict[str, Any]]:
    if raw_assumptions is None:
        items = []
    elif isinstance(raw_assumptions, list):
        items = raw_assumptions
    else:
        items = [raw_assumptions]
    return [
        _normalize_json_item(
            item,
            user_id=user_id,
            venture_id=venture_id,
            evidence_by_id=evidence_by_id,
        )
        for item in items
    ]


def upgrade():
    connection = op.get_bind()
    op.add_column(
        "assumption_record",
        sa.Column(
            "provenance",
            sa.String(length=30),
            nullable=True,
            server_default="LEGACY_UNKNOWN",
        ),
    )

    assumption = sa.table(
        "assumption_record",
        sa.column("id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("venture_id", sa.Integer()),
        sa.column("phase", sa.Integer()),
        sa.column("assumption_text", sa.Text()),
        sa.column("assumption_type", sa.String(length=50)),
        sa.column("status", sa.String(length=30)),
        sa.column("evidence_ids", sa.JSON()),
        sa.column("provenance", sa.String(length=30)),
        sa.column("source_action_id", sa.Integer()),
        sa.column("source_version", sa.String(length=100)),
    )
    evidence = sa.table(
        "evidence_ledger_entry",
        sa.column("id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("venture_id", sa.Integer()),
        sa.column("strength", sa.String(length=20)),
        sa.column("externally_validated", sa.Boolean()),
        sa.column("validated_by", sa.String(length=200)),
        sa.column("stale_at", sa.DateTime()),
    )
    venture = sa.table(
        "venture_record",
        sa.column("id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("assumptions", sa.JSON()),
    )

    evidence_by_id = {
        row.id: row
        for row in connection.execute(sa.select(evidence)).all()
    }
    for row in connection.execute(sa.select(assumption)).all():
        linked_evidence = _owned_evidence(row, evidence_by_id)
        assumption_type = str(row.assumption_type or "").strip().upper()
        if assumption_type == "BELIEF":
            assumption_type = "USER_BELIEF"
        elif assumption_type == "AI_RESEARCH":
            # Legacy records have no durable provider invocation provenance.
            assumption_type = "HYPOTHESIS"
        elif assumption_type in _EVIDENCE_DERIVED_TYPES:
            assumption_type = _strongest_type(linked_evidence)
        elif assumption_type not in _ALLOWED_TYPES:
            assumption_type = "HYPOTHESIS"

        status = str(row.status or "").strip().upper()
        if status not in _ALLOWED_STATUSES:
            status = "UNTESTED"
        elif status == "VALIDATED" and not _supports_validation(linked_evidence):
            status = "UNTESTED"

        connection.execute(
            assumption.update()
            .where(assumption.c.id == row.id)
            .values(
                assumption_type=assumption_type,
                status=status,
                evidence_ids=[item.id for item in linked_evidence],
                provenance=_row_provenance(row, linked_evidence),
            )
        )

    for row in connection.execute(sa.select(venture)).all():
        normalized = _normalize_venture_assumptions(
            row.assumptions,
            user_id=row.user_id,
            venture_id=row.id,
            evidence_by_id=evidence_by_id,
        )
        if normalized != (row.assumptions or []):
            connection.execute(
                venture.update()
                .where(venture.c.id == row.id)
                .values(assumptions=normalized)
            )

    with op.batch_alter_table("assumption_record") as batch_op:
        batch_op.alter_column(
            "assumption_type",
            existing_type=sa.String(length=50),
            nullable=False,
            server_default="HYPOTHESIS",
        )
        batch_op.alter_column(
            "provenance",
            existing_type=sa.String(length=30),
            nullable=False,
            server_default="LEGACY_UNKNOWN",
        )
        batch_op.create_check_constraint(
            "ck_assumption_record_type",
            "assumption_type IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_TYPES
            ) + ")",
        )
        batch_op.create_check_constraint(
            "ck_assumption_record_status",
            "status IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_STATUSES
            ) + ")",
        )
        batch_op.create_check_constraint(
            "ck_assumption_record_provenance",
            "provenance IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_PROVENANCES
            ) + ")",
        )
        batch_op.create_check_constraint(
            "ck_assumption_record_ai_provenance",
            "assumption_type <> 'AI_RESEARCH' OR provenance = 'AI_PROVIDER'",
        )


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        connection.execute(sa.text(
            "LOCK TABLE assumption_record, venture_record IN ACCESS EXCLUSIVE MODE"
        ))

    assumption = sa.table(
        "assumption_record",
        sa.column("id", sa.Integer()),
    )
    venture = sa.table(
        "venture_record",
        sa.column("assumptions", sa.JSON()),
    )
    if connection.scalar(sa.select(sa.func.count()).select_from(assumption)):
        raise RuntimeError(
            "Cannot downgrade assumption provenance while assumption rows exist "
            "because their origin would be lost"
        )
    if any(
        value
        for value in connection.execute(
            sa.select(venture.c.assumptions)
        ).scalars()
    ):
        raise RuntimeError(
            "Cannot downgrade assumption provenance while venture assumptions "
            "exist because their origin would be lost"
        )

    with op.batch_alter_table("assumption_record") as batch_op:
        batch_op.drop_constraint(
            "ck_assumption_record_ai_provenance",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_assumption_record_provenance",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_assumption_record_status",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_assumption_record_type",
            type_="check",
        )
        batch_op.alter_column(
            "assumption_type",
            existing_type=sa.String(length=50),
            nullable=False,
            server_default="BELIEF",
        )
        batch_op.drop_column("provenance")
