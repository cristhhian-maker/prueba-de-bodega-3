from rest_framework.response import Response
from rest_framework.views import exception_handler

from bodega.services import DomainError


def custom_exception_handler(exc, context):
    """
    Normaliza las respuestas de error de dominio y de DRF en un formato uniforme:
    {
        "status_code": 409,
        "code": "insufficient_stock",
        "detail": "Mensaje descriptivo...",
        "errors": {...}  # opcional
    }
    """
    if isinstance(exc, DomainError):
        payload = {
            'status_code': exc.status_code,
            'code': exc.code,
            'detail': exc.detail,
        }
        if exc.errors is not None:
            payload['errors'] = exc.errors
        return Response(payload, status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and 'detail' in data and len(data) == 1:
        payload = {
            'status_code': response.status_code,
            'code': getattr(data['detail'], 'code', 'error'),
            'detail': str(data['detail']),
        }
    else:
        payload = {
            'status_code': response.status_code,
            'code': 'validation_error' if response.status_code == 400 else 'error',
            'detail': 'Error de validación en los datos enviados.' if response.status_code == 400 else 'Error en la solicitud.',
            'errors': data,
        }
    response.data = payload
    return response
