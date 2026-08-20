"""Dashboard API - Executive summary and business insights"""
import os
import tempfile
from datetime import datetime
from io import BytesIO

from flask import Blueprint, current_app, jsonify, send_file
from flask_cors import cross_origin
from sqlalchemy import text

from ..models.assessment import (
    User,
    db,
    lock_user_erasure_fences,
    lock_user_rows_for_update,
)
from ..services.complete_user_generator import CompleteUserGenerator
from ..services.dashboard_service import DashboardDataGenerator
from ..services.personal_cache_service import (
    PersonalCacheState,
    dashboard_summary_cache_key,
    read_fenced_json_cache,
    write_fenced_json_cache,
)
from ..services.test_data_generator import TestDataGenerator
from ..utils.auth import verify_session_token
from ..utils.redis_client import get_redis_client
from ..utils.test_fixtures import non_production_test_helpers_enabled

dashboard_bp = Blueprint('dashboard', __name__)

# Services
dashboard_service = DashboardDataGenerator()
test_data_generator = TestDataGenerator()
complete_user_generator = CompleteUserGenerator()

_DASHBOARD_CACHE_TTL = 300  # 5 minutes


def _dashboard_data_unavailable_response():
    """Return one non-disclosing response for cache failure or erasure fence."""
    return jsonify({
        'success': False,
        'error': 'Dashboard data is temporarily unavailable. Try again.',
        'error_code': 'DASHBOARD_DATA_UNAVAILABLE',
        'retryable': True,
    }), 503


def _lock_dashboard_disclosure_boundary(user_id: int) -> bool:
    """Serialize the final dashboard disclosure with account erasure."""
    user_id = int(user_id)
    try:
        # Dashboard generation is read-only and its payload is materialized.
        # Reset the read transaction before taking the canonical advisory ->
        # User order, then retain both locks through request teardown.
        db.session.rollback()
        lock_user_erasure_fences([user_id])
        locked_owners = lock_user_rows_for_update([user_id])
        owner = locked_owners[0] if locked_owners else None
        return owner is not None and owner.password_hash != 'DELETED'
    except Exception as exc:
        current_app.logger.error(
            "[Dashboard] final founder-data boundary failed error_type=%s",
            type(exc).__name__,
        )
        return False


def _test_helpers_available():
    return non_production_test_helpers_enabled()


def _test_helpers_disabled_response():
    return jsonify({'error': 'Endpoint not found'}), 404


@dashboard_bp.route('/executive-summary', methods=['GET'])
@dashboard_bp.route('/api/dashboard/executive-summary', methods=['GET'])
@cross_origin()
def get_executive_summary():
    """Get comprehensive executive summary for authenticated user"""
    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    user_id = int(user.id)
    current_app.logger.info("[Dashboard] Executive summary requested (user_id=%s)", user_id)

    # Try Redis cache first
    redis = get_redis_client()
    cache_key = dashboard_summary_cache_key(user_id)
    if redis is None and os.environ.get('REDIS_URL'):
        return _dashboard_data_unavailable_response()

    if redis is not None:
        cache_state, cached = read_fenced_json_cache(
            redis,
            user_id=user_id,
            cache_key=cache_key,
        )
        if cache_state is not PersonalCacheState.AVAILABLE:
            return _dashboard_data_unavailable_response()
        if cached is not None:
            if not _lock_dashboard_disclosure_boundary(user_id):
                return _dashboard_data_unavailable_response()
            final_state, final_cached = read_fenced_json_cache(
                redis,
                user_id=user_id,
                cache_key=cache_key,
            )
            if (
                final_state is not PersonalCacheState.AVAILABLE
                or final_cached is None
            ):
                return _dashboard_data_unavailable_response()
            current_app.logger.info(
                "[Dashboard] Cache HIT (user_id=%s)",
                user_id,
            )
            return jsonify({
                'success': True,
                'data': final_cached,
                'generated_at': datetime.utcnow().isoformat(),
                'from_cache': True
            })

    dashboard_data = dashboard_service.generate_executive_summary(user_id)

    # Store in cache
    if redis is not None:
        publication_state = write_fenced_json_cache(
            redis,
            user_id=user_id,
            cache_key=cache_key,
            data=dashboard_data,
            ttl_seconds=_DASHBOARD_CACHE_TTL,
        )
        if publication_state is not PersonalCacheState.AVAILABLE:
            return _dashboard_data_unavailable_response()

    if not _lock_dashboard_disclosure_boundary(user_id):
        return _dashboard_data_unavailable_response()

    if redis is not None:
        final_state, final_cached = read_fenced_json_cache(
            redis,
            user_id=user_id,
            cache_key=cache_key,
        )
        if (
            final_state is not PersonalCacheState.AVAILABLE
            or final_cached is None
        ):
            return _dashboard_data_unavailable_response()
        dashboard_data = final_cached

    return jsonify({
        'success': True,
        'data': dashboard_data,
        'generated_at': datetime.utcnow().isoformat()
    })


def refresh_executive_summary():
    """Refresh dashboard data for authenticated user"""
    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # Invalidate cache so fresh data is served on next GET
    redis = get_redis_client()
    if redis:
        try:
            redis.delete(dashboard_summary_cache_key(user.id))
        except Exception as exc:
            current_app.logger.warning(
                "[Dashboard] Cache invalidation failed (error_type=%s)",
                type(exc).__name__,
            )

    current_app.logger.info("[Dashboard] Refresh requested (user_id=%s)", user.id)
    dashboard_data = dashboard_service.refresh_dashboard_data(user.id)

    return jsonify({
        'success': True,
        'data': dashboard_data,
        'refreshed_at': datetime.utcnow().isoformat()
    })


def get_sub_element_details(element_key):
    """Get detailed data for specific business sub-element"""
    # Use proper session authentication
    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    
    current_app.logger.info(
        "[Dashboard] Sub-element requested (user_id=%s, element=%s)",
        user.id,
        element_key,
    )
    
    sub_element_data = dashboard_service.get_sub_element_details(user.id, element_key)
    
    if not sub_element_data:
        return jsonify({'success': False, 'error': f'Sub-element "{element_key}" not found'}), 404
    
    return jsonify({
        'success': True,
        'data': sub_element_data,
        'element_key': element_key
    })


def get_dashboard_metrics():
    """Get aggregated dashboard metrics for the authenticated user."""
    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    current_app.logger.info("[Dashboard] Metrics requested (user_id=%s)", user.id)
    metrics = dashboard_service.get_dashboard_metrics(user.id)

    return jsonify({
        'success': True,
        'data': metrics,
        'user_specific': True
    })


@dashboard_bp.route('/health', methods=['GET'])
@dashboard_bp.route('/api/dashboard/health', methods=['GET'])
@cross_origin()
def dashboard_health_check():
    """
    Health check endpoint for dashboard service
    """
    try:
        # Test database connection
        db.session.execute(text('SELECT 1'))
        
        # Test dashboard service initialization
        dashboard_service._generate_fallback_data('health-check')
        
        return jsonify({
            'success': True,
            'status': 'healthy',
            'service': 'executive-summary-dashboard',
            'timestamp': datetime.utcnow().isoformat(),
            'components': {
                'database': 'connected',
                'rule_based_insights': 'operational',
                'dashboard_generator': 'functional'
            }
        })
        
    except Exception as exc:
        current_app.logger.error(
            "Dashboard health check failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'status': 'unhealthy',
            'error': 'Dashboard health check failed'
        }), 500

def get_all_sub_elements():
    """
    Get list of all available sub-elements with basic info
    """
    _user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        sub_elements = dashboard_service.business_sub_elements
        
        return jsonify({
            'success': True,
            'data': {
                'count': len(sub_elements),
                'sub_elements': [
                    {
                        'key': element['key'],
                        'title': element['title'],
                        'definition': element['definition']
                    }
                    for element in sub_elements
                ]
            }
        })
        
    except Exception as exc:
        current_app.logger.error(
            "Sub-elements list retrieval failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to retrieve sub-elements list'
        }), 500

def get_ai_insights():
    """Get AI insights for the authenticated user."""
    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        current_app.logger.info("[Dashboard] AI insights requested (user_id=%s)", user.id)

        dashboard_data = dashboard_service.generate_executive_summary(user.id)
        ai_insights = dashboard_data.get('ai_insights', {})
        ai_insights['overall_score'] = dashboard_data.get('overall_score', 0)
        ai_insights['data_completeness'] = dashboard_data.get('data_completeness', 0)

        return jsonify({
            'success': True,
            'data': ai_insights,
        })

    except Exception as exc:
        current_app.logger.error(
            "[Dashboard] AI insights retrieval failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to retrieve AI insights',
        }), 500

@dashboard_bp.route('/api/dashboard/test-data/create', methods=['POST'])
@cross_origin()
def create_test_data():
    """
    Create comprehensive test data (admin / dev only — requires authentication).
    """
    if not _test_helpers_available():
        return _test_helpers_disabled_response()

    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        current_app.logger.info("[Dashboard] Creating test data (user_id=%s)", user.id)

        user_id = test_data_generator.create_complete_test_scenario()
        
        if user_id:
            return jsonify({
                'success': True,
                'message': 'Test data created successfully',
                'test_user_id': str(user_id),
                'next_steps': [
                    f'Access dashboard with user_id={user_id}',
                    f'Test API endpoint: /api/dashboard/executive-summary?user_id={user_id}',
                    'View results in frontend: /dashboard/executive-summary'
                ]
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to create test data'
            }), 500
            
    except Exception as exc:
        current_app.logger.error(
            "Test data creation failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to create test data'
        }), 500

@dashboard_bp.route('/api/dashboard/test-data/cleanup', methods=['DELETE'])
@cross_origin()
def cleanup_test_data():
    """Clean up test data (requires authentication)."""
    if not _test_helpers_available():
        return _test_helpers_disabled_response()

    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        current_app.logger.info("[Dashboard] Cleaning up test data (user_id=%s)", user.id)
        
        success = test_data_generator.cleanup_test_data('executive_test_user')
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Test data cleaned up successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'No test data found to clean up'
            })
            
    except Exception as exc:
        current_app.logger.error(
            "Test data cleanup failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to cleanup test data'
        }), 500

@dashboard_bp.route('/api/dashboard/complete-user/create', methods=['POST'])
@cross_origin()
def create_complete_user():
    """Create a complete test user (requires authentication)."""
    if not _test_helpers_available():
        return _test_helpers_disabled_response()

    user, user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        current_app.logger.info("[Dashboard] Creating complete user (user_id=%s)", user.id)
        
        user_id = complete_user_generator.create_complete_user()
        
        if user_id:
            return jsonify({
                'success': True,
                'message': 'Complete user created successfully',
                'user_id': user_id,
                'username': 'sarah_chen_founder',
                'description': 'Sarah Chen - Former Product Manager building AI-powered project management SaaS',
                'completion': '100% (all 7 assessments fully completed)',
                'total_responses': '50+ realistic, high-quality responses'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to create complete user'
            }), 500
            
    except Exception as exc:
        current_app.logger.error(
            "Complete user creation failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to create complete user'
        }), 500

@dashboard_bp.route('/api/dashboard/complete-user/export/<int:user_id>', methods=['GET'])
@cross_origin()
def export_complete_user(user_id):
    """
    Export the authenticated user's deterministic fixture data to JSON.
    """
    if not _test_helpers_available():
        return _test_helpers_disabled_response()

    user, _user_session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    target_user = db.session.get(User, user_id)
    if not target_user or target_user.id != user.id:
        return jsonify({
            'success': False,
            'error': 'Failed to export user data'
        }), 404

    try:
        current_app.logger.info(
            "Exporting complete-user fixture (actor_user_id=%s, target_user_id=%s)",
            user.id,
            user_id,
        )

        with tempfile.TemporaryDirectory(
            prefix='changepreneurship-fixture-export-',
        ) as tmp_dir:
            filename = os.path.join(tmp_dir, f'user_{user_id}_export.json')
            export_data = complete_user_generator.export_to_json(user_id, filename)
            if export_data:
                with open(filename, 'rb') as export_file:
                    export_payload = export_file.read()

        if export_data:
            return send_file(
                BytesIO(export_payload),
                mimetype='application/json',
                as_attachment=True,
                download_name=f'user_{target_user.id}_complete_data.json',
            )
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to export user data'
            }), 404
            
    except Exception as exc:
        current_app.logger.error(
            "Complete-user fixture export failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Failed to export user data'
        }), 500

# Error handlers
@dashboard_bp.errorhandler(404)
def not_found_error(error):
    return jsonify({
        'success': False,
        'error': 'Endpoint not found',
        'available_endpoints': [
            '/api/dashboard/executive-summary',
            '/api/dashboard/executive-summary/refresh',
            '/api/dashboard/sub-element/<key>',
            '/api/dashboard/metrics',
            '/api/dashboard/health',
            '/api/dashboard/insights'
        ]
    }), 404

@dashboard_bp.errorhandler(500)
def internal_error(error):
    return jsonify({
        'success': False,
        'error': 'Internal server error',
        'message': 'An unexpected error occurred'
    }), 500
