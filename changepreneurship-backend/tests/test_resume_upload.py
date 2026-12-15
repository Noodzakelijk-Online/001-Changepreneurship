import io
import zlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pypdf import PdfWriter
from pypdf._text_extraction._text_extractor import TextExtraction
from pypdf.generic import ByteStringObject, DictionaryObject, EncodedStreamObject, NameObject
from werkzeug.datastructures import FileStorage
from werkzeug.test import EnvironBuilder

from src.routes import data_import as data_import_routes
from src.services import upload_malware_scanner
from src.services.resume_analysis_service import (
    ResumeFileTooLarge,
    _bounded_ascii85_decode,
    _bounded_pdf_decode_context,
)


class _ScannerSocket:
    def __init__(self, response):
        self.response = response

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def settimeout(self, _timeout):
        pass

    def sendall(self, _data):
        pass

    def recv(self, _size):
        response, self.response = self.response, b''
        return response


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def _resume_request(client, headers, content: bytes, filename: str):
    return client.post(
        '/api/data/import/resume',
        headers=headers,
        data={'file': (io.BytesIO(content), filename)},
        content_type='multipart/form-data',
    )


def test_resume_upload_requires_an_authenticated_session(client):
    response = _resume_request(client, {}, b'Experienced product manager ' * 10, 'resume.txt')

    assert response.status_code == 401


def test_resume_upload_rejects_malformed_pdf_as_a_client_error(client):
    registration = _register(client, 'bad_resume_pdf')

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'%PDF-not-a-real-document' + b'x' * 100,
        'resume.pdf',
    )

    assert response.status_code == 400
    assert response.json['error'] == 'Could not process the uploaded resume'


def test_resume_upload_accepts_a_pdf_header_with_a_bounded_binary_preamble(client):
    registration = _register(client, 'preamble_resume_pdf')
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({
        NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type1'),
        NameObject('/BaseFont'): NameObject('/Helvetica'),
    })
    page[NameObject('/Resources')] = DictionaryObject({
        NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)}),
    })
    stream = EncodedStreamObject()
    stream._data = (
        b'BT /F1 12 Tf (Product manager with customer research and SaaS roadmap '
        b'experience for startup teams.) Tj ET'
    )
    page[NameObject('/Contents')] = writer._add_object(stream)
    pdf = io.BytesIO()
    writer.write(pdf)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'\x00binary-preamble\x00' + pdf.getvalue(),
        'resume.pdf',
    )

    assert response.status_code == 200
    assert response.json['profile']['resume_uploaded_at'] is not None


def test_resume_upload_enforces_a_bounded_read(client, monkeypatch):
    registration = _register(client, 'oversized_resume')
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_BYTES', 8)
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_REQUEST_BYTES', 100_000)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'longer than eight bytes',
        'resume.txt',
    )

    assert response.status_code == 413
    assert response.json['error'] == 'Resume exceeds a processing limit'


def test_resume_upload_caps_chunked_multipart_before_parsing(client, monkeypatch):
    registration = _register(client, 'chunked_resume')
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_REQUEST_BYTES', 256)
    boundary = b'----resume-boundary'
    body = (
        b'--' + boundary + b'\r\n'
        b'Content-Disposition: form-data; name="file"; filename="resume.txt"\r\n'
        b'Content-Type: text/plain\r\n\r\n'
        + b'A' * 400
        + b'\r\n--' + boundary + b'--\r\n'
    )
    environ = EnvironBuilder(
        path='/api/data/import/resume',
        method='POST',
        headers={
            'Authorization': f"Bearer {registration['session_token']}",
            'Content-Type': f'multipart/form-data; boundary={boundary.decode()}',
        },
    ).get_environ()
    environ['wsgi.input'] = io.BytesIO(body)
    environ['wsgi.input_terminated'] = True
    environ.pop('CONTENT_LENGTH', None)

    response = client.open(environ)

    assert response.status_code == 413
    assert response.json['error'] == 'Resume file exceeds the 5 MB upload limit'


def test_resume_upload_enforces_the_extracted_text_limit_for_txt(client, monkeypatch):
    registration = _register(client, 'oversized_resume_text')
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_TEXT_CHARS', 8)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'longer than eight decoded characters',
        'resume.txt',
    )

    assert response.status_code == 413
    assert response.json['error'] == 'Resume exceeds a processing limit'


def test_resume_upload_preflights_compressed_pdf_content_streams(client, monkeypatch):
    registration = _register(client, 'compressed_resume_pdf')
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_TEXT_CHARS', 100)

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    stream = EncodedStreamObject()
    stream[NameObject('/Filter')] = NameObject('/FlateDecode')
    stream._data = zlib.compress(b'A' * 5_000)
    page[NameObject('/Contents')] = writer._add_object(stream)
    pdf = io.BytesIO()
    writer.write(pdf)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        pdf.getvalue(),
        'resume.pdf',
    )

    assert response.status_code == 413
    assert response.json['error'] == 'Resume exceeds a processing limit'


def test_resume_upload_rejects_oversized_pdf_text_before_page_materialization(client, monkeypatch):
    registration = _register(client, 'oversized_pdf_text')
    monkeypatch.setattr(data_import_routes, 'MAX_RESUME_TEXT_CHARS', 100)

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({
        NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type1'),
        NameObject('/BaseFont'): NameObject('/Helvetica'),
    })
    page[NameObject('/Resources')] = DictionaryObject({
        NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)}),
    })
    stream = EncodedStreamObject()
    stream._data = b'BT /F1 12 Tf (' + b'A' * 120 + b') Tj ET'
    page[NameObject('/Contents')] = writer._add_object(stream)
    pdf = io.BytesIO()
    writer.write(pdf)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        pdf.getvalue(),
        'resume.pdf',
    )

    assert response.status_code == 413
    assert response.json['error'] == 'Resume exceeds a processing limit'


def test_pdf_font_mapping_expansion_is_bounded_before_large_string_allocation():
    font = SimpleNamespace(
        encoding={1: 'A'},
        character_map={'A': 'X' * 100},
        space_char=' ',
        space_width=1,
        get_text_width=lambda _character: 1,
    )
    actual_str_size = {'str_widths': 0.0, 'str_height': 0.0}

    with pytest.raises(ResumeFileTooLarge, match='Extracted resume text exceeds'):
        with _bounded_pdf_decode_context(1_000, max_text_chars=16):
            TextExtraction._handle_tj(
                SimpleNamespace(char_spacing=0.0, word_spacing=0.0, char_scale=1.0, output=''),
                '',
                [ByteStringObject(b'\x01')],
                [1, 0, 0, 1, 0, 0],
                [1, 0, 0, 1, 0, 0],
                None,
                font,
                (0,),
                12,
                False,
                None,
                actual_str_size,
            )


def test_pdf_operand_widths_preserve_pypdf_semantics_for_text_and_named_encodings():
    from src.services.resume_analysis_service import _text_extractor

    matrix = [1, 0, 0, 1, 0, 0]
    font = SimpleNamespace(
        encoding='utf-8',
        character_map={},
        space_char=' ',
        space_width=3.5,
        get_text_width=lambda character: float(ord(character)),
    )
    dictionary_font = SimpleNamespace(
        encoding={1: 'é'},
        character_map={},
        space_char=' ',
        space_width=3.5,
        get_text_width=lambda character: float(ord(character)),
    )
    with _bounded_pdf_decode_context(100, max_text_chars=100):
        get_text_operands = _text_extractor.get_text_operands
        encoded = get_text_operands([ByteStringObject('é '.encode())], matrix, matrix, font, (0,))
        literal = get_text_operands(['A '], matrix, matrix, font, (0,))
        dictionary_encoded = get_text_operands([ByteStringObject(b'\x01 ')], matrix, matrix, dictionary_font, (0,))
        dictionary_fallback = get_text_operands([ByteStringObject(b'\x80')], matrix, matrix, dictionary_font, (0,))

    assert encoded == ('é ', False, float(ord('é')) + 3.5)
    assert literal == ('A ', True, float(ord('A')) + 3.5)
    assert dictionary_encoded == ('é ', False, 4.5)
    assert dictionary_fallback == ('\u0080', False, 128.0)

    oversized_dictionary_font = SimpleNamespace(
        encoding={1: 'X' * 17},
        character_map={},
        space_char=' ',
        space_width=3.5,
        get_text_width=lambda character: float(ord(character)),
    )
    with _bounded_pdf_decode_context(100, max_text_chars=16):
        with pytest.raises(ResumeFileTooLarge, match='Extracted resume text exceeds'):
            _text_extractor.get_text_operands(
                [ByteStringObject(b'\x01')], matrix, matrix, oversized_dictionary_font, (0,)
            )


def test_pdf_mixed_direction_text_preserves_completed_run_semantics():
    from src.services.resume_analysis_service import _text_extractor

    matrix = [1, 0, 0, 1, 0, 0]
    font = SimpleNamespace(character_map={})
    with _bounded_pdf_decode_context(100, max_text_chars=100):
        result = _text_extractor.get_display_str(
            '', matrix, matrix, None, font, 'ab\u05d0\u05d1cd', 12, False, None
        )

    assert result == ('cd', False, 'ab\u05d1\u05d0')


def test_pdf_ascii85_decode_accepts_standard_pdf_framing():
    assert _bounded_ascii85_decode(b'87cURD]j7BEbo80~>', 100) == b'Hello world!'


def test_pdf_ascii85_zero_shorthand_is_bounded_before_decoding():
    with pytest.raises(ResumeFileTooLarge):
        _bounded_ascii85_decode(b'z' * 5 + b'~>', 16)


def test_resume_upload_accepts_a_small_valid_txt_resume(client):
    registration = _register(client, 'valid_resume')
    content = (
        b'Product Manager with 8 years of SaaS, customer research, and growth experience. '
        b'Led product roadmaps, built cross-functional teams, and shipped B2B software.'
    )

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        content,
        'resume.txt',
    )

    assert response.status_code == 200
    assert response.json['profile']['resume_uploaded_at'] is not None


def test_resume_upload_rejects_when_configured_scanner_is_unreachable(client, app, monkeypatch):
    registration = _register(client, 'scanner_unavailable_resume')
    for key, value in {
        'UPLOAD_MALWARE_SCANNER': 'clamav',
        'UPLOAD_MALWARE_SCANNER_HOST': 'scanner.internal',
        'UPLOAD_MALWARE_SCANNER_PORT': '3310',
        'UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS': '1',
    }.items():
        monkeypatch.setitem(app.config, key, value)
    monkeypatch.setattr(
        upload_malware_scanner.socket,
        'create_connection',
        Mock(side_effect=OSError('scanner unavailable')),
    )

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'Product manager with 8 years of SaaS, customer research, and growth experience. ' * 2,
        'resume.txt',
    )

    assert response.status_code == 503
    assert response.json['error'] == 'Upload safety scanner is unavailable'


def test_resume_upload_reports_detected_malware_as_a_client_error(client, app, monkeypatch):
    registration = _register(client, 'scanner_detected_resume')
    monkeypatch.setitem(app.config, 'UPLOAD_MALWARE_SCANNER', 'clamav')
    monkeypatch.setitem(app.config, 'UPLOAD_MALWARE_SCANNER_HOST', 'scanner.internal')
    monkeypatch.setattr(
        upload_malware_scanner.socket,
        'create_connection',
        lambda *_args: _ScannerSocket(b'stream: Eicar-Test-Signature FOUND\0'),
    )

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        b'Product manager with customer research experience. ' * 3,
        'resume.txt',
    )

    assert response.status_code == 422
    assert response.json['error'] == 'Uploaded file failed the safety scan'


def test_resume_upload_sanitizes_a_path_traversal_filename_without_writing_to_disk(client, monkeypatch):
    registration = _register(client, 'traversal_resume')
    content = b'Product manager with 8 years of SaaS research, roadmap, and customer discovery experience. ' * 2
    save = Mock(side_effect=AssertionError('resume uploads must not write the client filename to disk'))
    monkeypatch.setattr(FileStorage, 'save', save)

    response = _resume_request(
        client,
        {'Authorization': f"Bearer {registration['session_token']}"},
        content,
        '../../outside-the-upload-root.txt',
    )

    assert response.status_code == 200
    assert response.json['profile']['resume_uploaded_at'] is not None
    save.assert_not_called()


def test_resume_upload_rejects_binary_txt_and_double_extensions(client):
    registration = _register(client, 'hostile_resume')
    headers = {'Authorization': f"Bearer {registration['session_token']}"}

    binary_response = _resume_request(client, headers, b'valid text\x00hidden binary payload' * 10, 'resume.txt')
    executable_response = _resume_request(client, headers, b'ignored', 'resume.pdf.exe')

    assert binary_response.status_code == 400
    assert binary_response.json['error'] == 'Could not process the uploaded resume'
    assert executable_response.status_code == 400
    assert executable_response.json['error'] == 'Unsupported file type. Upload a PDF or TXT file.'
