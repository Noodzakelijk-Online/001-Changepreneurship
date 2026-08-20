"""Apply assumption provenance truth fixes to already-stamped databases.

Revision ID: assumption_provenance_forward
Revises: assumption_provenance_truth
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import sqlalchemy as sa
from alembic import op


revision = "assumption_provenance_forward"
down_revision = "assumption_provenance_truth"
branch_labels = None
depends_on = None


_POSTGRES_LOCK_TIMEOUT = "5s"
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

# Keep this immutable migration snapshot aligned with the freshness policy that
# existed when revision 04 shipped.  Importing application code here would make
# historical upgrades change when the runtime policy changes later.
_FRESHNESS_TTL_DAYS = {
    "customer_interview": 180,
    "market_signal": 90,
    "competitor_proof": 120,
    "survey": 180,
    "prototype_test": 90,
    "revenue_signal": 60,
    "mentor_feedback": 365,
    "document_upload": 365,
    "external_integration": 180,
    "letter_of_intent": 120,
    "pilot_result": 90,
    "repeat_purchase": 60,
    "referral": 180,
    "INTERVIEW": 180,
    "SURVEY": 180,
    "PAYMENT": 60,
    "SIGNUP": 90,
    "LOI": 120,
    "PILOT": 90,
    "REPEAT": 60,
    "REFERRAL": 180,
    "THIRDPARTY": 120,
}
_DEFAULT_TTL_DAYS = 180


def _sqlstate(error: BaseException) -> str | None:
    original = getattr(error, "orig", error)
    return (
        getattr(original, "sqlstate", None)
        or getattr(original, "pgcode", None)
    )


def _acquire_write_barrier(connection) -> None:
    """Serialize all snapshots/backfills, failing closed on lock contention."""
    if connection.dialect.name == "postgresql":
        timeout = str(_POSTGRES_LOCK_TIMEOUT).strip().lower()
        if timeout.endswith("ms"):
            amount = timeout[:-2]
        elif timeout.endswith("s"):
            amount = timeout[:-1]
        else:
            amount = ""
        if not amount.isdigit() or int(amount) <= 0:
            raise RuntimeError("Invalid PostgreSQL migration lock timeout")
        # Do not run a SELECT before acquiring the locks: at REPEATABLE READ it
        # could pin the exact stale snapshot this barrier exists to prevent.
        connection.exec_driver_sql(
            f"SET LOCAL lock_timeout = '{timeout}'"
        )
        try:
            connection.execute(sa.text(
                "LOCK TABLE venture_record, evidence_ledger_entry, "
                "assumption_record IN ACCESS EXCLUSIVE MODE"
            ))
        except sa.exc.DBAPIError as error:
            if _sqlstate(error) == "55P03":
                raise RuntimeError(
                    "Assumption provenance forward migration could not acquire "
                    "its database write barrier within "
                    f"{_POSTGRES_LOCK_TIMEOUT}; the transaction must be rolled "
                    "back and retried"
                ) from error
            raise
    elif connection.dialect.name == "sqlite":
        # pysqlite defers BEGIN until the first write. Establish its
        # database-wide writer lock before taking any snapshot.
        connection.execute(sa.text(
            "UPDATE venture_record SET assumptions = assumptions WHERE 0"
        ))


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


def _freshness_ttl_days(evidence_type: Any) -> int:
    raw_type = str(evidence_type or "").strip()
    return _FRESHNESS_TTL_DAYS.get(
        raw_type,
        _FRESHNESS_TTL_DAYS.get(
            raw_type.lower(),
            _FRESHNESS_TTL_DAYS.get(
                raw_type.upper(),
                _DEFAULT_TTL_DAYS,
            ),
        ),
    )


def _as_datetime(value: Any, *, row_id: int, field_name: str) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    raise RuntimeError(
        "Evidence freshness backfill found an unsupported "
        f"{field_name} for evidence_ledger_entry id={row_id}"
    )


def _derived_stale_at(row) -> datetime:
    if row.created_at is None:
        raise RuntimeError(
            "Evidence freshness backfill requires created_at "
            f"for evidence_ledger_entry id={row.id}"
        )
    created_at = _as_datetime(
        row.created_at,
        row_id=row.id,
        field_name="created_at",
    )
    collected_at = (
        _as_datetime(
            row.collected_at,
            row_id=row.id,
            field_name="collected_at",
        )
        if row.collected_at is not None
        else None
    )
    # The old routes accepted future and overflowing collection dates.  Such a
    # value is not a trustworthy freshness origin; creation time is the latest
    # defensible fallback and is guaranteed by the historical schema.
    base = (
        collected_at
        if collected_at is not None
        and collected_at.date() <= created_at.date()
        else created_at
    )
    try:
        return base + timedelta(days=_freshness_ttl_days(row.evidence_type))
    except OverflowError as error:
        raise RuntimeError(
            "Evidence freshness backfill overflowed for "
            f"evidence_ledger_entry id={row.id}"
        ) from error


def _repair_legacy_stale_at(connection, evidence) -> None:
    candidate_rows = connection.execute(
        sa.select(
            evidence.c.id,
            evidence.c.evidence_type,
            evidence.c.collected_at,
            evidence.c.created_at,
            evidence.c.stale_at,
        )
    ).all()
    legacy_rows = [
        row
        for row in candidate_rows
        if row.stale_at is None
        or (
            row.collected_at is not None
            and row.created_at is not None
            and _as_datetime(
                row.collected_at,
                row_id=row.id,
                field_name="collected_at",
            ).date()
            > _as_datetime(
                row.created_at,
                row_id=row.id,
                field_name="created_at",
            ).date()
        )
    ]
    if not legacy_rows:
        return

    connection.execute(
        evidence.update()
        .where(evidence.c.id == sa.bindparam("_backfill_evidence_id"))
        .values(stale_at=sa.bindparam("_backfill_stale_at")),
        [
            {
                "_backfill_evidence_id": row.id,
                "_backfill_stale_at": _derived_stale_at(row),
            }
            for row in legacy_rows
        ],
    )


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
        and str(row.strength or "").strip().upper() in {"DIRECT", "BEHAVIORAL"}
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


def _fallback_row_provenance(row) -> str:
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


def _normalize_row(row, evidence_by_id: dict[int, Any]) -> dict[str, Any]:
    linked = _owned_evidence(row, evidence_by_id)
    provenance = str(row.provenance or "").strip().upper()
    if provenance not in _ALLOWED_PROVENANCES:
        provenance = ""

    assumption_type = str(row.assumption_type or "").strip().upper()
    if assumption_type == "BELIEF":
        assumption_type = "USER_BELIEF"
    elif assumption_type == "AI_RESEARCH":
        if linked:
            assumption_type = _strongest_type(linked)
        elif provenance != "AI_PROVIDER":
            assumption_type = "HYPOTHESIS"
    elif assumption_type in _EVIDENCE_DERIVED_TYPES:
        assumption_type = _strongest_type(linked)
        if linked:
            provenance = "EVIDENCE"
        elif provenance == "EVIDENCE":
            provenance = ""
    elif assumption_type not in _ALLOWED_TYPES:
        assumption_type = "HYPOTHESIS"

    if linked:
        provenance = "EVIDENCE"
    elif not provenance or provenance == "EVIDENCE":
        provenance = _fallback_row_provenance(row)

    status = str(row.status or "").strip().upper()
    if status not in _ALLOWED_STATUSES:
        status = "UNTESTED"
    elif status == "VALIDATED" and not _supports_validation(linked):
        status = "UNTESTED"

    return {
        "assumption_type": assumption_type,
        "status": status,
        "evidence_ids": [item.id for item in linked],
        "provenance": provenance,
    }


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
        if linked:
            assumption_type = _strongest_type(linked)
        elif provenance != "AI_PROVIDER":
            assumption_type = "HYPOTHESIS"
    elif assumption_type in _EVIDENCE_DERIVED_TYPES:
        assumption_type = _strongest_type(linked)
        if linked:
            provenance = "EVIDENCE"
        elif provenance == "EVIDENCE":
            provenance = ""

    status = str(item.get("status") or "").strip().upper()
    if status:
        if status not in _ALLOWED_STATUSES:
            status = "UNTESTED"
        elif status == "VALIDATED" and not _supports_validation(linked):
            status = "TESTED" if item.get("tested") else "UNTESTED"
        item["status"] = status

    if linked:
        provenance = "EVIDENCE"
    elif not provenance or provenance == "EVIDENCE":
        provenance = "TEMPLATE" if _json_template(item) else "LEGACY_UNKNOWN"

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


def _check_constraint_names(connection, table_name: str) -> set[str]:
    return {
        constraint["name"]
        for constraint in sa.inspect(connection).get_check_constraints(table_name)
        if constraint.get("name")
    }


def _install_truth_constraints(connection) -> None:
    assumption_constraint = "ck_assumption_record_evidence_truth"
    assumption_constraints = _check_constraint_names(
        connection,
        "assumption_record",
    )
    with op.batch_alter_table("assumption_record") as batch_op:
        if assumption_constraint in assumption_constraints:
            batch_op.drop_constraint(assumption_constraint, type_="check")
        batch_op.create_check_constraint(
            assumption_constraint,
            "(json_array_length(evidence_ids) = 0 "
            "AND provenance <> 'EVIDENCE' "
            "AND assumption_type NOT IN (" + ", ".join(
                f"'{value}'" for value in sorted(_EVIDENCE_DERIVED_TYPES)
            ) + ") AND status <> 'VALIDATED') OR "
            "(json_array_length(evidence_ids) > 0 "
            "AND provenance = 'EVIDENCE')",
        )

    if (
        "ck_evidence_ledger_no_self_validation"
        not in _check_constraint_names(connection, "evidence_ledger_entry")
    ):
        with op.batch_alter_table("evidence_ledger_entry") as batch_op:
            batch_op.create_check_constraint(
                "ck_evidence_ledger_no_self_validation",
                "externally_validated = false AND validated_by IS NULL",
            )


def upgrade():
    connection = op.get_bind()
    _acquire_write_barrier(connection)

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
        sa.column("evidence_type", sa.String(length=50)),
        sa.column("strength", sa.String(length=20)),
        sa.column("collected_at", sa.Date()),
        sa.column("externally_validated", sa.Boolean()),
        sa.column("validated_by", sa.String(length=200)),
        sa.column("stale_at", sa.DateTime()),
        sa.column("created_at", sa.DateTime()),
    )
    venture = sa.table(
        "venture_record",
        sa.column("id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("assumptions", sa.JSON()),
    )

    # Older phase/action writers left stale_at NULL, which every live consumer
    # interprets as perpetually fresh.  The canonical writer also accepted
    # future collection dates and could persist a false far-future expiry.
    # Repair both cases before evidence preserves or revokes validation.
    _repair_legacy_stale_at(connection, evidence)

    evidence_by_id = {
        row.id: row
        for row in connection.execute(sa.select(evidence)).all()
    }
    connection.execute(
        evidence.update()
        .where(sa.or_(
            evidence.c.externally_validated.is_(True),
            evidence.c.validated_by.is_not(None),
        ))
        .values(externally_validated=False, validated_by=None)
    )

    for row in connection.execute(sa.select(assumption)).all():
        normalized = _normalize_row(row, evidence_by_id)
        current = {
            "assumption_type": row.assumption_type,
            "status": row.status,
            "evidence_ids": row.evidence_ids,
            "provenance": row.provenance,
        }
        if normalized != current:
            connection.execute(
                assumption.update()
                .where(assumption.c.id == row.id)
                .values(**normalized)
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

    _install_truth_constraints(connection)


def downgrade():
    connection = op.get_bind()
    assumption_constraint = "ck_assumption_record_evidence_truth"
    if assumption_constraint in _check_constraint_names(
        connection,
        "assumption_record",
    ):
        with op.batch_alter_table("assumption_record") as batch_op:
            batch_op.drop_constraint(assumption_constraint, type_="check")

    evidence_constraint = "ck_evidence_ledger_no_self_validation"
    if evidence_constraint in _check_constraint_names(
        connection,
        "evidence_ledger_entry",
    ):
        with op.batch_alter_table("evidence_ledger_entry") as batch_op:
            batch_op.drop_constraint(evidence_constraint, type_="check")

    # The forward normalization is intentionally irreversible, but the schema
    # now matches the unmodified revision-03 migration after downgrade.
