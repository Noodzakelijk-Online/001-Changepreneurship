import io
import base64
import re
import threading
import zlib
from contextlib import contextmanager
from datetime import datetime

from pypdf import PdfReader
from pypdf.generic import ArrayObject, EncodedStreamObject, StreamObject
import pypdf._text_extraction as _text_extraction
from pypdf._text_extraction import _text_extractor
from pypdf._text_extraction._text_extractor import TextExtraction


class ResumeExtractionError(ValueError):
    """The supplied resume cannot be safely processed."""


class ResumeFileTooLarge(ResumeExtractionError):
    """The uploaded resume exceeds a processing limit."""


_PDF_DECODE_LOCK = threading.Lock()
_BOUNDED_DATA_ATTRIBUTE = '_resume_bounded_data'


class _BoundedPdfText(str):
    """String used to stop pypdf text buffers before they exceed the budget."""

    __slots__ = ('_limit',)

    def __new__(cls, value: str = '', limit: int = 0):
        if len(value) > limit:
            raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
        instance = super().__new__(cls, value)
        instance._limit = limit
        return instance

    def _append(self, other: str, *, reverse: bool = False):
        if not isinstance(other, str):
            return NotImplemented
        if len(self) + len(other) > self._limit:
            raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
        value = str.__add__(other, self) if reverse else str.__add__(self, other)
        return type(self)(value, self._limit)

    def __add__(self, other: str):
        return self._append(other)

    def __radd__(self, other: str):
        return self._append(other, reverse=True)

    __iadd__ = __add__


def _resolve_pdf_object(value):
    """Resolve an indirect PDF object without decoding stream contents."""
    return value.get_object() if hasattr(value, 'get_object') else value


def _bounded_flate_decode(data: bytes, limit: int) -> bytes:
    """Decode Flate data without allowing an unbounded decompression result."""
    try:
        decoder = zlib.decompressobj()
        output = decoder.decompress(data, limit + 1)
        if len(output) > limit or decoder.unconsumed_tail or not decoder.eof:
            raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
        output += decoder.flush(limit + 1 - len(output))
    except ResumeFileTooLarge:
        raise
    except (TypeError, ValueError, zlib.error) as exc:
        raise ResumeExtractionError('Could not decode a PDF content stream') from exc
    if len(output) > limit:
        raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    return output


def _bounded_ascii_hex_decode(data: bytes, limit: int) -> bytes:
    output = bytearray()
    pending = None
    for value in data:
        if value == ord('>'):
            break
        if chr(value).isspace():
            continue
        if value not in b'0123456789abcdefABCDEF':
            raise ResumeExtractionError('Could not decode a PDF content stream')
        if pending is None:
            pending = value
            continue
        output.append(int(bytes((pending, value)), 16))
        pending = None
        if len(output) > limit:
            raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    if pending is not None:
        output.append(int(bytes((pending, ord('0'))), 16))
    if len(output) > limit:
        raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    return bytes(output)


def _bounded_ascii85_decode(data: bytes, limit: int) -> bytes:
    # PDF ASCII85 also supports the ``z`` shorthand, which expands four bytes
    # from one input character.  Count it explicitly before calling the
    # decoder; a plain four-for-five bound would let a run of ``z`` values
    # allocate an arbitrarily large result first.
    payload = data.split(b'~>', 1)[0]
    if payload.startswith(b'<~'):
        payload = payload[2:]
    significant = [value for value in payload if value not in b' \t\r\n\x0b']
    zero_groups = significant.count(ord('z'))
    regular_groups = len(significant) - zero_groups
    worst_case_size = zero_groups * 4 + ((regular_groups + 4) // 5) * 4
    if worst_case_size > limit:
        raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    try:
        # PDF ASCII85 streams use the ``~>`` terminator but do not require
        # Adobe's ``<~`` opening marker.  Strip the PDF framing and use the
        # non-Adobe decoder so valid PDF streams are accepted consistently.
        decoded = base64.a85decode(payload, adobe=False, ignorechars=b' \t\r\n\x0b')
        if len(decoded) > limit:
            raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
        return decoded
    except (ValueError, zlib.error) as exc:
        raise ResumeExtractionError('Could not decode a PDF content stream') from exc


def _bounded_run_length_decode(data: bytes, limit: int) -> bytes:
    output = bytearray()
    index = 0
    while index < len(data):
        length = data[index]
        index += 1
        if length == 128:
            break
        if length < 128:
            count = length + 1
            chunk = data[index:index + count]
            index += count
            if len(chunk) != count:
                raise ResumeExtractionError('Could not decode a PDF content stream')
            output.extend(chunk)
        else:
            count = 257 - length
            if index >= len(data):
                raise ResumeExtractionError('Could not decode a PDF content stream')
            output.extend(data[index:index + 1] * count)
            index += 1
        if len(output) > limit:
            raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    return bytes(output)


def _bounded_decode_pdf_stream(stream: StreamObject, limit: int) -> bytes:
    """Bound supported PDF content filters before pypdf extracts text."""
    raw_data = getattr(stream, '_data', b'')
    if len(raw_data) > limit:
        raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')

    filter_value = _resolve_pdf_object(stream.get('/Filter')) if '/Filter' in stream else None
    if filter_value is None:
        filters = []
    elif isinstance(filter_value, (ArrayObject, list, tuple)):
        filters = list(filter_value)
    else:
        filters = [filter_value]

    data = raw_data
    for filter_name in filters:
        normalized = str(_resolve_pdf_object(filter_name)).lstrip('/')
        if normalized in {'FlateDecode', 'Fl'}:
            data = _bounded_flate_decode(data, limit)
        elif normalized in {'ASCIIHexDecode', 'AHx'}:
            data = _bounded_ascii_hex_decode(data, limit)
        elif normalized in {'ASCII85Decode', 'A85'}:
            data = _bounded_ascii85_decode(data, limit)
        elif normalized in {'RunLengthDecode', 'RL'}:
            data = _bounded_run_length_decode(data, limit)
        else:
            # LZW/image/encryption filters can expand outside this bounded
            # decoder. Refuse them before pypdf performs an unbounded decode.
            raise ResumeExtractionError('PDF contains an unsupported content stream filter')
        if len(data) > limit:
            raise ResumeFileTooLarge('PDF content stream exceeds the processing limit')
    return data


class _PdfDecodeBudget:
    """Reserve bounded decoded bytes for every stream pypdf touches."""

    def __init__(self, limit: int):
        self.limit = limit
        self._reserved: dict[int, int] = {}
        self._completed: set[int] = set()
        self._total_reserved = 0

    def preflight(self, stream: StreamObject) -> None:
        key = id(stream)
        if key in self._reserved or key in self._completed:
            return
        remaining = self.limit - self._total_reserved
        if remaining <= 0:
            raise ResumeFileTooLarge('PDF content streams exceed the processing limit')
        decoded = _bounded_decode_pdf_stream(stream, remaining)
        decoded_size = len(decoded)
        self._reserved[key] = decoded_size
        self._total_reserved += decoded_size

    def complete(self, stream: StreamObject, decoded: bytes) -> None:
        key = id(stream)
        if key in self._completed:
            return
        expected_size = self._reserved.pop(key, None)
        if expected_size is None:
            self.preflight(stream)
            expected_size = self._reserved.pop(key, 0)
        self._total_reserved -= expected_size
        if len(decoded) > self.limit - self._total_reserved:
            raise ResumeFileTooLarge('PDF content streams exceed the processing limit')
        self._total_reserved += len(decoded)
        self._completed.add(key)


@contextmanager
def _bounded_pdf_decode_context(max_decoded_bytes: int, max_text_chars: int | None = None):
    """Guard pypdf's recursive stream decoding for one extraction request."""
    budget = _PdfDecodeBudget(max_decoded_bytes)
    text_limit = max_decoded_bytes if max_text_chars is None else max_text_chars
    with _PDF_DECODE_LOCK:
        original_stream_get_data = StreamObject.get_data
        original_encoded_get_data = EncodedStreamObject.get_data
        original_text_setattr = TextExtraction.__setattr__
        original_handle_tj = TextExtraction._handle_tj
        original_get_text_operands = _text_extractor.get_text_operands
        original_get_display_str = _text_extractor.get_display_str

        def guarded_stream_get_data(stream):
            cached = getattr(stream, _BOUNDED_DATA_ATTRIBUTE, None)
            if cached is not None:
                return cached
            budget.preflight(stream)
            decoded = original_stream_get_data(stream)
            budget.complete(stream, decoded)
            setattr(stream, _BOUNDED_DATA_ATTRIBUTE, decoded)
            return decoded

        def guarded_encoded_get_data(stream):
            cached = getattr(stream, _BOUNDED_DATA_ATTRIBUTE, None)
            if cached is not None:
                return cached
            budget.preflight(stream)
            # EncodedStreamObject.get_data creates a temporary decoded stream
            # and calls StreamObject.get_data on it.  Restore the original base
            # method for that internal call to avoid double-counting the same
            # decoded bytes in the request budget.
            StreamObject.get_data = original_stream_get_data
            try:
                decoded = original_encoded_get_data(stream)
            finally:
                StreamObject.get_data = guarded_stream_get_data
            budget.complete(stream, decoded)
            setattr(stream, _BOUNDED_DATA_ATTRIBUTE, decoded)
            return decoded

        def guarded_text_setattr(extractor, name, value):
            if name in {'text', 'output'} and isinstance(value, str):
                value = _BoundedPdfText(value, text_limit)
            original_text_setattr(extractor, name, value)

        def bounded_text_width(characters, font) -> float:
            """Match pypdf width semantics with a bounded character cache."""
            widths = 0.0
            width_cache = {}
            for character in characters:
                if character == font.space_char:
                    widths += font.space_width
                    continue
                if character in width_cache:
                    widths += width_cache[character]
                    continue
                width = font.get_text_width(character)
                widths += width
                if len(width_cache) < 256:
                    width_cache[character] = width
            return widths

        def bounded_text_width(characters, font) -> float:
            """Match pypdf width semantics with a small, bounded character cache."""
            widths = 0.0
            width_cache = {}
            for character in characters:
                if character == font.space_char:
                    widths += font.space_width
                    continue
                if character in width_cache:
                    widths += width_cache[character]
                    continue
                width = font.get_text_width(character)
                widths += width
                if len(width_cache) < 256:
                    width_cache[character] = width
            return widths

        def guarded_get_text_operands(operands, cm_matrix, tm_matrix, font, orientations):
            """Bound font decoding before pypdf allocates mapped text."""
            matrix = _text_extraction.mult(tm_matrix, cm_matrix)
            if _text_extraction.orient(matrix) not in orientations or not operands:
                return '', False, 0.0
            operand = operands[0]
            if isinstance(operand, str):
                return operand, True, bounded_text_width(operand, font)

            encoded = operand
            if isinstance(font.encoding, str):
                try:
                    decoded = encoded.decode(font.encoding, 'surrogatepass')
                except Exception:
                    decoded = encoded.decode(
                        'utf-16-be' if font.encoding == 'charmap' else 'charmap',
                        'surrogatepass',
                    )
                if len(decoded) > text_limit:
                    raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
                widths = bounded_text_width(decoded, font)
            else:
                pieces = []
                decoded_length = 0
                for byte in encoded:
                    piece = font.encoding.get(byte, chr(byte))
                    decoded_length += len(piece)
                    if decoded_length > text_limit:
                        raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
                    pieces.append(piece)
                decoded = ''.join(pieces)
                # pypdf measures dictionary-encoded text using its raw byte
                # characters. Iterate without materializing a second string;
                # byte alphabets have at most 256 distinct cache entries.
                widths = bounded_text_width((chr(byte) for byte in encoded), font)
            return decoded, False, widths

        def guarded_get_display_str(
            text,
            cm_matrix,
            tm_matrix,
            font_resource,
            font,
            text_operands,
            font_size,
            rtl_dir,
            visitor_text,
        ):
            """Bound character-map expansion while preserving pypdf's bidi handling."""
            completed_text = []
            completed_length = 0

            def append_mapped(value, current, *, reverse=False):
                if completed_length + len(current) + len(value) > text_limit:
                    raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
                return value + current if reverse else current + value

            def complete_current_text():
                nonlocal text, completed_length
                if completed_length + len(text) > text_limit:
                    raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
                completed_text.append(text)
                completed_length += len(text)
                text = ''

            for raw_character in text_operands:
                mapped = font.character_map.get(raw_character, raw_character)
                if len(mapped) != 1 or _text_extraction.is_char_neutral(
                    mapped,
                    _text_extraction.CUSTOM_RTL_SPECIAL_CHARS,
                ):
                    text = append_mapped(mapped, text, reverse=rtl_dir)
                elif _text_extraction.is_char_rtl(
                    mapped,
                    _text_extraction.CUSTOM_RTL_MIN,
                    _text_extraction.CUSTOM_RTL_MAX,
                ):
                    if not rtl_dir:
                        rtl_dir = True
                        if visitor_text is not None:
                            visitor_text(text, cm_matrix, tm_matrix, font_resource, font_size)
                        complete_current_text()
                    text = append_mapped(mapped, text, reverse=True)
                else:
                    if rtl_dir:
                        rtl_dir = False
                        if visitor_text is not None:
                            visitor_text(text, cm_matrix, tm_matrix, font_resource, font_size)
                        complete_current_text()
                    text = append_mapped(mapped, text)
            return text, rtl_dir, ''.join(completed_text)

        def guarded_handle_tj(extractor, text, operands, *args, **kwargs):
            # Reject a raw text operand before pypdf decodes it through a font
            # map. This keeps a single malicious operand from creating a large
            # temporary string before the bounded buffer sees it.
            raw_size = sum(
                len(operand)
                for operand in operands
                if isinstance(operand, (str, bytes, bytearray))
            )
            if len(text) + raw_size > text_limit:
                raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
            return original_handle_tj(extractor, text, operands, *args, **kwargs)

        StreamObject.get_data = guarded_stream_get_data
        EncodedStreamObject.get_data = guarded_encoded_get_data
        TextExtraction.__setattr__ = guarded_text_setattr
        TextExtraction._handle_tj = guarded_handle_tj
        _text_extractor.get_text_operands = guarded_get_text_operands
        _text_extractor.get_display_str = guarded_get_display_str
        try:
            yield budget
        finally:
            StreamObject.get_data = original_stream_get_data
            EncodedStreamObject.get_data = original_encoded_get_data
            TextExtraction.__setattr__ = original_text_setattr
            TextExtraction._handle_tj = original_handle_tj
            _text_extractor.get_text_operands = original_get_text_operands
            _text_extractor.get_display_str = original_get_display_str


def _validate_pdf_content_streams(reader, budget: _PdfDecodeBudget) -> None:
    """Preflight direct page streams before extraction follows resource links."""
    for page in reader.pages:
        if '/Contents' not in page:
            continue
        contents = _resolve_pdf_object(page.raw_get('/Contents'))
        streams = list(contents) if isinstance(contents, (ArrayObject, list, tuple)) else [contents]
        for stream in streams:
            stream = _resolve_pdf_object(stream)
            if not isinstance(stream, StreamObject):
                raise ResumeExtractionError('Could not read a PDF content stream')
            budget.preflight(stream)


SKILL_CLUSTERS = {
    'product': ['product', 'roadmap', 'user research', 'ux', 'feature', 'backlog', 'discovery'],
    'engineering': ['python', 'javascript', 'react', 'node', 'api', 'backend', 'frontend', 'engineering', 'software'],
    'sales': ['sales', 'account executive', 'closing', 'pipeline', 'crm', 'bdr'],
    'marketing': ['marketing', 'seo', 'content', 'brand', 'growth', 'acquisition', 'campaign'],
    'operations': ['operations', 'process', 'supply chain', 'logistics', 'project management'],
    'finance': ['finance', 'financial', 'fp&a', 'budget', 'forecast', 'pricing'],
    'leadership': ['manager', 'head of', 'director', 'lead', 'led', 'managed', 'built team'],
}

INDUSTRY_KEYWORDS = {
    'saas': ['saas', 'software as a service'],
    'fintech': ['fintech', 'payments', 'banking', 'finance'],
    'healthtech': ['healthtech', 'healthcare', 'medical', 'clinical'],
    'edtech': ['edtech', 'education', 'learning'],
    'ecommerce': ['ecommerce', 'e-commerce', 'retail', 'shopify'],
    'b2b': ['b2b', 'enterprise'],
    'consumer': ['consumer', 'b2c'],
    'ai': ['ai', 'artificial intelligence', 'machine learning', 'llm'],
}


class ResumeAnalysisService:
    def extract_text(
        self,
        file_storage,
        *,
        max_bytes: int,
        max_pages: int = 50,
        max_text_chars: int = 1_000_000,
    ):
        filename = (file_storage.filename or '').lower()
        data = file_storage.read(max_bytes + 1)
        file_storage.stream.seek(0)

        if len(data) > max_bytes:
            raise ResumeFileTooLarge('Resume file exceeds the upload size limit')

        if filename.endswith('.pdf'):
            # PDF readers allow a short binary preamble before the header.
            # Keep the search bounded so arbitrary leading data cannot bypass
            # the upload-size and parser limits.
            header_offset = data[:1024].find(b'%PDF-')
            if header_offset < 0:
                raise ResumeExtractionError('Uploaded file is not a valid PDF')
            # Normalize the already-bounded preamble before handing the stream
            # to pypdf.  pypdf 6.15 tightened header validation, while the
            # application contract deliberately accepts a PDF header within the
            # first 1024 bytes.  Removing only the bytes before the validated
            # %PDF marker preserves that contract and also restores the common
            # producer case where xref/startxref offsets were written relative
            # to the PDF body before a transport preamble was added.
            pdf_data = data[header_offset:]
            try:
                # Content streams contain drawing operators as well as text,
                # so allow a bounded overhead over the extracted-text budget.
                # The guard wraps pypdf itself so page trees, object streams,
                # fonts, CMaps, and recursively referenced Form XObjects are
                # all preflighted before pypdf can inflate them.
                with _bounded_pdf_decode_context(max_text_chars * 2, max_text_chars=max_text_chars) as budget:
                    reader = PdfReader(io.BytesIO(pdf_data))
                    if len(reader.pages) > max_pages:
                        raise ResumeFileTooLarge('PDF has too many pages to process')
                    _validate_pdf_content_streams(reader, budget)
                    text_parts = []
                    extracted_chars = 0
                    for page in reader.pages:
                        page_text = page.extract_text() or ''
                        # Count separators too, so the joined result never exceeds
                        # the bounded text budget even when a PDF has many pages.
                        extracted_chars += len(page_text) + (1 if text_parts else 0)
                        if extracted_chars > max_text_chars:
                            raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
                        text_parts.append(page_text)
                    return '\n'.join(text_parts).strip()
            except ResumeExtractionError:
                raise
            except Exception as exc:
                raise ResumeExtractionError('Could not read the uploaded PDF') from exc

        if b'\x00' in data:
            raise ResumeExtractionError('Uploaded TXT file contains unsupported binary data')
        text = data.decode('utf-8-sig', errors='replace')
        if len(text) > max_text_chars:
            raise ResumeFileTooLarge('Extracted resume text exceeds the processing limit')
        return text.strip()

    def analyze(self, text):
        normalized = re.sub(r'\s+', ' ', text or '').strip()
        lower = normalized.lower()
        lines = [line.strip() for line in (text or '').splitlines() if line.strip()]

        email = self._search(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', normalized)
        phone = self._search(r'(\+?\d[\d\s().-]{7,}\d)', normalized)
        linkedin_url = self._search(r'https?://(?:www\.)?linkedin\.com/[^\s]+', normalized)

        years_experience = self._infer_years_experience(lower)
        current_role = self._infer_current_role(lines)
        skill_clusters = self._infer_clusters(lower, SKILL_CLUSTERS)
        industries = self._infer_clusters(lower, INDUSTRY_KEYWORDS)
        leadership_strength = 'leadership' in skill_clusters
        education_level = self._infer_education(lower)
        completeness_score = self._compute_completeness_score(
            email=email,
            phone=phone,
            current_role=current_role,
            years_experience=years_experience,
            skill_clusters=skill_clusters,
            industries=industries,
            text_length=len(normalized),
        )

        founder_strengths = []
        if 'product' in skill_clusters:
            founder_strengths.append('Strong product discovery and customer understanding signal')
        if 'engineering' in skill_clusters:
            founder_strengths.append('Technical execution signal that supports faster MVP iteration')
        if 'sales' in skill_clusters or 'marketing' in skill_clusters:
            founder_strengths.append('Go-to-market signal from commercial or growth experience')
        if leadership_strength:
            founder_strengths.append('Leadership signal suggests better team-building and execution leverage')
        if years_experience >= 8:
            founder_strengths.append('Meaningful professional depth that can translate into founder credibility')
        if not founder_strengths:
            founder_strengths.append('Some professional experience detected, but not enough signal for strong specialization yet')

        likely_edges = []
        if 'fintech' in industries or 'healthtech' in industries or 'edtech' in industries:
            likely_edges.append('Domain expertise signal can improve founder-market fit in regulated or specialized markets')
        if 'b2b' in industries or 'saas' in industries:
            likely_edges.append('Good signal for B2B workflow, SaaS, or service-led startup opportunities')
        if 'consumer' in industries or 'marketing' in skill_clusters:
            likely_edges.append('Potential strength in consumer positioning, messaging, or acquisition')

        possible_gaps = []
        if 'engineering' not in skill_clusters:
            possible_gaps.append('Technical build capability is not strongly visible from the CV')
        if 'sales' not in skill_clusters and 'marketing' not in skill_clusters:
            possible_gaps.append('Go-to-market and distribution strength is not strongly visible from the CV')
        if not leadership_strength:
            possible_gaps.append('Leadership or team management evidence is limited')
        if completeness_score < 55:
            possible_gaps.append('The uploaded CV is sparse, so the system should treat this as weak enrichment rather than a high-confidence founder profile')

        strongest_matches = self._venture_fit(skill_clusters, industries, positive=True)
        weaker_matches = self._venture_fit(skill_clusters, industries, positive=False)

        recommendations = []
        if 'engineering' not in skill_clusters:
            recommendations.append('If pursuing a software-heavy venture, consider validating technical execution support early')
        if 'sales' not in skill_clusters and 'marketing' not in skill_clusters:
            recommendations.append('Strengthen customer discovery and go-to-market planning before scaling the idea')
        if not industries:
            recommendations.append('Add more domain context through assessment answers because the CV alone does not show a clear market edge')
        if not recommendations:
            recommendations.append('Use this profile as an additive founder-fit signal, then combine it with assessment answers for stronger venture recommendations')

        parsed_data = {
            'contact': {
                'email': email,
                'phone': phone,
                'linkedin_url': linkedin_url,
            },
            'inferred_profile': {
                'current_role': current_role,
                'years_experience': years_experience,
                'education_level': education_level,
                'skill_clusters': skill_clusters,
                'industries': industries,
                'leadership_signal': leadership_strength,
                'completeness_score': completeness_score,
            },
            'generated_at': datetime.utcnow().isoformat(),
        }

        analysis = {
            'summary': self._build_summary(current_role, years_experience, skill_clusters, industries, completeness_score),
            'founder_strengths': founder_strengths,
            'likely_edges': likely_edges,
            'possible_gaps': possible_gaps,
            'venture_fit': {
                'strongest_matches': strongest_matches,
                'weaker_matches': weaker_matches,
            },
            'recommendations': recommendations,
            'confidence': min(95, max(35, completeness_score)),
        }

        suggested_profile = {
            'currentRole': current_role or '',
            'experience': years_experience or '',
        }

        return {
            'parsed_data': parsed_data,
            'analysis': analysis,
            'suggested_profile': suggested_profile,
        }

    def _search(self, pattern, text):
        match = re.search(pattern, text or '', flags=re.IGNORECASE)
        return match.group(0).strip() if match else ''

    def _infer_current_role(self, lines):
        for line in lines[:12]:
            if len(line) > 80:
                continue
            lower = line.lower()
            if any(token in lower for token in ['engineer', 'manager', 'director', 'founder', 'product', 'designer', 'consultant', 'analyst', 'marketer', 'sales']):
                return line
        return lines[1] if len(lines) > 1 else ''

    def _infer_years_experience(self, text):
        explicit = re.search(r'(\d{1,2})\+?\s+years?', text)
        if explicit:
            return int(explicit.group(1))

        years = [int(y) for y in re.findall(r'\b(20\d{2}|19\d{2})\b', text)]
        if years:
            earliest = min(years)
            return max(0, min(datetime.utcnow().year - earliest, 40))
        return 0

    def _infer_clusters(self, text, mapping):
        found = []
        for label, keywords in mapping.items():
            if any(keyword in text for keyword in keywords):
                found.append(label)
        return found

    def _infer_education(self, text):
        if any(token in text for token in ['phd', 'doctorate']):
            return 'doctorate'
        if any(token in text for token in ['master', 'msc', 'mba']):
            return 'masters'
        if any(token in text for token in ['bachelor', 'bsc', 'ba ']):
            return 'bachelors'
        return 'unknown'

    def _compute_completeness_score(self, **kwargs):
        score = 20
        if kwargs.get('email'):
            score += 10
        if kwargs.get('phone'):
            score += 5
        if kwargs.get('current_role'):
            score += 15
        if kwargs.get('years_experience'):
            score += 15
        score += min(len(kwargs.get('skill_clusters', [])) * 8, 20)
        score += min(len(kwargs.get('industries', [])) * 5, 10)
        if kwargs.get('text_length', 0) > 1200:
            score += 5
        return min(score, 100)

    def _venture_fit(self, skill_clusters, industries, positive=True):
        positives = []
        negatives = []

        if 'engineering' in skill_clusters and 'saas' in industries:
            positives.append('B2B SaaS or workflow tools')
        if 'product' in skill_clusters:
            positives.append('Discovery-heavy digital products')
        if 'sales' in skill_clusters or 'marketing' in skill_clusters:
            positives.append('Service-led or distribution-sensitive ventures')
        if 'operations' in skill_clusters:
            positives.append('Operationally complex or execution-heavy businesses')
        if 'fintech' in industries or 'healthtech' in industries or 'edtech' in industries:
            positives.append('Domain-specific ventures where background knowledge matters')

        if 'engineering' not in skill_clusters:
            negatives.append('Deep-tech products that require strong in-house technical execution from day one')
        if 'sales' not in skill_clusters and 'marketing' not in skill_clusters:
            negatives.append('Acquisition-heavy products that depend on strong early distribution mechanics')
        if not industries:
            negatives.append('Highly domain-specific ventures where prior market context is a major advantage')

        values = positives if positive else negatives
        if not values:
            values = ['Generalist-friendly early-stage opportunities'] if positive else ['No strong negative fit detected from CV alone']
        return values[:3]

    def _build_summary(self, current_role, years_experience, skill_clusters, industries, completeness_score):
        role_text = current_role or 'Background signal is limited'
        skills_text = ', '.join(skill_clusters[:3]) if skill_clusters else 'no strong specialization detected'
        industries_text = ', '.join(industries[:2]) if industries else 'no clear domain specialization detected'
        years_text = f'{years_experience}+ years of experience' if years_experience else 'experience duration unclear'
        return (
            f'{role_text}. Resume suggests {years_text}, with visible strength clusters in {skills_text}. '
            f'Domain exposure appears strongest in {industries_text}. Confidence in this enrichment is {completeness_score}%.'
        )
