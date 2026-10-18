"""Bounded HTML-to-PDF rendering for user-owned deliverable exports."""

MAX_EXPORT_HTML_BYTES = 2 * 1024 * 1024


def render_html_pdf(markup: str) -> bytes:
    """Render self-contained, escaped HTML without a filesystem/network base URL."""
    if not isinstance(markup, str):
        raise TypeError('PDF input must be text')
    if len(markup.encode('utf-8')) > MAX_EXPORT_HTML_BYTES:
        raise ValueError('PDF input exceeds the export size limit')
    from weasyprint import HTML
    return HTML(string=markup).write_pdf()
