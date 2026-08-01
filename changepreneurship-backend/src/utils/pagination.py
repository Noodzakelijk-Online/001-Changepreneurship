"""Small shared helpers for bounded offset pagination."""


def page_args(args, *, default_per_page: int, max_per_page: int = 100) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(args.get("per_page", args.get("limit", default_per_page)))
    except (TypeError, ValueError):
        per_page = default_per_page
    return page, max(1, min(per_page, max_per_page))


def paginate_query(query, *, page: int, per_page: int):
    total = query.order_by(None).count()
    total_pages = (total + per_page - 1) // per_page if total else 0
    page = min(page, total_pages) if total_pages else 1
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    return rows, {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
    }
