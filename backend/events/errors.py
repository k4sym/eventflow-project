"""One JSON shape for every API error (ПР 13):

    {"status": 400, "code": "validation_error", "detail": "first readable message", "errors": {...}}

`errors` appears only for validation errors and keeps DRF's per-field lists.
Extra keys (e.g. "tier" and "left" for sold_out) sit at the top level.
"""
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db.models import ProtectedError
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


def error_body(status_code, code, detail, errors=None, **extra):
    body = {'status': status_code, 'code': code, 'detail': str(detail)}
    if errors is not None:
        body['errors'] = errors
    body.update(extra)
    return body


def error_response(status_code, code, detail, errors=None, **extra):
    return Response(error_body(status_code, code, detail, errors, **extra), status=status_code)


def first_message(data):
    """The first human-readable string in a nested DRF error structure."""
    if isinstance(data, dict):
        for value in data.values():
            found = first_message(value)
            if found:
                return found
        return ''
    if isinstance(data, (list, tuple)):
        for value in data:
            found = first_message(value)
            if found:
                return found
        return ''
    return str(data) if data is not None else ''


def _code_for(exc):
    if isinstance(exc, exceptions.ValidationError):
        return 'validation_error'
    if isinstance(exc, (exceptions.NotAuthenticated,)):
        return 'not_authenticated'
    if isinstance(exc, exceptions.AuthenticationFailed):
        codes = exc.get_codes()
        if isinstance(codes, dict):
            codes = codes.get('code', 'authentication_failed')
        return codes if isinstance(codes, str) else 'authentication_failed'
    if isinstance(exc, exceptions.PermissionDenied):
        return 'csrf_failed' if str(exc.detail).startswith('CSRF Failed') else 'permission_denied'
    if isinstance(exc, DjangoPermissionDenied):  # DRF turns it into a 403 response but keeps the original class
        return 'permission_denied'
    if isinstance(exc, (exceptions.NotFound, Http404)):
        return 'not_found'
    if isinstance(exc, exceptions.MethodNotAllowed):
        return 'method_not_allowed'
    if isinstance(exc, exceptions.Throttled):
        return 'throttled'
    if isinstance(exc, exceptions.ParseError):
        return 'parse_error'
    if isinstance(exc, exceptions.UnsupportedMediaType):
        return 'unsupported_media_type'
    return 'error'


def exception_handler(exc, context):
    if isinstance(exc, ProtectedError):
        return error_response(status.HTTP_409_CONFLICT, 'protected', 'Запись используется в других данных и не может быть удалена')

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # a real server error: Django returns 500 (JSON for /api/ via handler500)

    code = _code_for(exc)
    data = response.data
    if isinstance(exc, exceptions.ValidationError):
        errors = data if isinstance(data, dict) else {'non_field_errors': data}
        body = error_body(response.status_code, code, first_message(errors) or 'Проверьте данные', errors)
    else:
        # simplejwt puts {"detail", "code", "messages"} in detail; keep only the readable part.
        detail = data.get('detail', data) if isinstance(data, dict) else data
        body = error_body(response.status_code, code, first_message(detail) or 'Ошибка')
        if isinstance(exc, exceptions.Throttled) and exc.wait is not None:
            body['wait'] = round(exc.wait)
    response.data = body
    return response


# ---- Django-level errors (outside DRF views) ----

def csrf_failure(request, reason=''):
    return JsonResponse(error_body(403, 'csrf_failed', 'CSRF-токен отсутствует или неверен. Обновите страницу'),
                        status=403)


def api_not_found(request, exception=None):
    return JsonResponse(error_body(404, 'not_found', 'Адрес не найден'), status=404)


def api_bad_request(request, exception=None):
    # Also covers a Host header missing from DJANGO_ALLOWED_HOSTS and oversized request bodies.
    return JsonResponse(error_body(400, 'bad_request', 'Некорректный запрос'), status=400)


def api_forbidden(request, exception=None):
    return JsonResponse(error_body(403, 'permission_denied', 'Доступ запрещён'), status=403)


def api_server_error(request):
    return JsonResponse(error_body(500, 'server_error', 'Внутренняя ошибка сервера'), status=500)
