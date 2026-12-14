from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from .views import (
    ApiV1RootView,
    BodegaExternaActivaListAPIView,
    ConfirmacionRecepcionListCreateAPIView,
    ConfirmacionRetiroListCreateAPIView,
    DespachosPendientesListAPIView,
    InventarioListAPIView,
    ProductoCatalogoListAPIView,
    ProductoStockAPIView,
    SolicitudProductosDetailAPIView,
    SolicitudProductosListCreateAPIView,
    SucursalActivaListAPIView,
    TransferenciaDetailAPIView,
    TransferenciaListCreateAPIView,
)

app_name = 'bodega_api'

urlpatterns = [
    # Descubrimiento y documentación OpenAPI / Swagger
    path('', ApiV1RootView.as_view(), name='api_root'),
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='bodega_api:schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='bodega_api:schema'), name='redoc'),

    # Servicios para Sucursal (1 - 4)
    path('productos/', ProductoCatalogoListAPIView.as_view(), name='productos-catalogo'),
    path('productos/stock/', ProductoStockAPIView.as_view(), name='productos-stock'),
    path('solicitudes-productos/', SolicitudProductosListCreateAPIView.as_view(), name='solicitudes-list-create'),
    path('solicitudes-productos/<int:pk>/', SolicitudProductosDetailAPIView.as_view(), name='solicitudes-detail'),

    # Servicios para Otra Bodega (5 - 7)
    path('inventario/', InventarioListAPIView.as_view(), name='inventario-list'),
    path('transferencias/', TransferenciaListCreateAPIView.as_view(), name='transferencias-list-create'),
    path('transferencias/<int:pk>/', TransferenciaDetailAPIView.as_view(), name='transferencias-detail'),

    # Servicios para Transporte (8 - 9)
    path('despachos-pendientes/', DespachosPendientesListAPIView.as_view(), name='despachos-pendientes'),
    path('confirmaciones-retiro/', ConfirmacionRetiroListCreateAPIView.as_view(), name='confirmaciones-retiro'),

    # Servicio para Sucursal / Otra Bodega (10)
    path('confirmaciones-recepcion/', ConfirmacionRecepcionListCreateAPIView.as_view(), name='confirmaciones-recepcion'),

    # Catálogos auxiliares para clientes
    path('sucursales/', SucursalActivaListAPIView.as_view(), name='sucursales-activas'),
    path('bodegas-externas/', BodegaExternaActivaListAPIView.as_view(), name='bodegas-externas-activas'),
]
