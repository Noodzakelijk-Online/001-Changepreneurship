from datetime import datetime

from flask import Blueprint, jsonify, request, current_app
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from src.models.assessment import db, EntrepreneurProfile
from src.services.resume_analysis_service import (
    ResumeAnalysisService,
    ResumeExtractionError,
    ResumeFileTooLarge,
)
from src.services.upload_malware_scanner import (
    UploadMalwareScanner,
    UploadScanError,
    UploadThreatDetectedError,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.production_config import is_production_environment


data_import_bp = Blueprint('data_import', __name__)
resume_analysis_service = ResumeAnalysisService()

ALLOWED_RESUME_EXTENSIONS = {'.pdf', '.txt'}
MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_RESUME_REQUEST_BYTES = MAX_RESUME_BYTES + 16 * 1024
MAX_RESUME_TEXT_CHARS = 1_000_000


def _get_or_create_profile(user_id):
    return EntrepreneurProfile.get_or_create_for_user(user_id)


@data_import_bp.route('/resume', methods=['POST'])
@limiter.limit('10 per hour')
def upload_resume():
    user, _, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # Flask 3.1 supports a per-request content cap. Unlike a Content-Length
    # check, this also bounds chunked multipart bodies before the parser reads
    # them into FileStorage objects.
    request.max_content_length = MAX_RESUME_REQUEST_BYTES
    if request.content_length is not None and request.content_length > MAX_RESUME_REQUEST_BYTES:
        return jsonify({'error': 'Resume file exceeds the 5 MB upload limit'}), 413

    try:
        file = request.files.get('file')
    except RequestEntityTooLarge:
        return jsonify({'error': 'Resume file exceeds the 5 MB upload limit'}), 413
    if not file or not file.filename:
        return jsonify({'error': 'Resume file is required'}), 400

    filename = secure_filename(file.filename)
    ext = f".{filename.rsplit('.', 1)[-1].lower()}" if '.' in filename else ''
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        return jsonify({'error': 'Unsupported file type. Upload a PDF or TXT file.'}), 400

    try:
        UploadMalwareScanner.from_config(current_app.config).scan(
            file.stream,
            allow_disabled=not is_production_environment(),
        )
        text = resume_analysis_service.extract_text(
            file,
            max_bytes=MAX_RESUME_BYTES,
            max_text_chars=MAX_RESUME_TEXT_CHARS,
        )
        if not text or len(text.strip()) < 80:
            return jsonify({'error': 'Could not extract enough text from the uploaded resume'}), 400

        result = resume_analysis_service.analyze(text)

        profile = _get_or_create_profile(user.id)
        profile.set_json_field('resume_data', result['parsed_data'])
        profile.set_json_field('resume_analysis', result['analysis'])
        profile.resume_uploaded_at = datetime.utcnow()
        db.session.commit()

        return jsonify({
            'message': 'Resume analyzed successfully',
            'parsed_data': result['parsed_data'],
            'analysis': result['analysis'],
            'suggested_profile': result['suggested_profile'],
            'profile': profile.to_dict(),
        }), 200
    except ResumeFileTooLarge:
        return jsonify({'error': 'Resume exceeds a processing limit'}), 413
    except ResumeExtractionError:
        return jsonify({'error': 'Could not process the uploaded resume'}), 400
    except UploadThreatDetectedError as exc:
        current_app.logger.warning(
            'Resume upload blocked by malware scanner (error_type=%s)',
            type(exc).__name__,
        )
        return jsonify({'error': 'Uploaded file failed the safety scan'}), 422
    except UploadScanError as exc:
        current_app.logger.warning(
            'Resume upload rejected by safety scanner (error_type=%s)',
            type(exc).__name__,
        )
        return jsonify({'error': 'Upload safety scanner is unavailable'}), 503
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            'Resume import failed (error_type=%s)',
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to analyze resume'}), 500
