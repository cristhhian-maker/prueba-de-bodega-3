from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from bodega.models import (
    BodegaExterna,
    ConfirmacionRecepcion,
    ConfirmacionRetiro,
    ESTADOS_LISTOS_RETIRO,
    Producto,
    Solicitud,
    Sucursal,
    Transferencia,
)
from bodega.services import (
    ValidationDomainError,
    crear_solicitud_sucursal,
    crear_transferencia_bodega,
    obtener_stock_reservado_map,
    registrar_confirmacion_recepcion,
    registrar_confirmacion_retiro,
)
from .serializers import (
    BodegaExternaResumenSerializer,
    ConfirmacionRecepcionCreateSerializer,
    ConfirmacionRecepcionSerializer,
    ConfirmacionRetiroCreateSerializer,
    ConfirmacionRetiroSerializer,
    DespachoPendienteSerializer,
    InventarioProductoSerializer,
    ProductoCatalogoSerializer,
    ProductoStockSerializer,
    SolicitudCreateSerializer,
    SolicitudResponseSerializer,
    SucursalResumenSerializer,
    TransferenciaCreateSerializer,
    TransferenciaResponseSerializer,
)


def _parse_bool_param(value):
    if value is None:
        return None
    val = value.strip().lower()
    if val in ('1', 'true', 'si', 'sí', 'yes'):
        return True
    if val in ('0', 'false', 'no'):
        return False
    return None


class ApiV1RootView(APIView):
    """Índice descriptivo de los servicios REST publicados por Bodega."""

    @extend_schema(exclude=True)
    def get(self, request):
        base = request.build_absolute_uri('/api/v1/')
        return Response({
            'servicio': 'API REST Bodega - MusicPro',
            'version': 'v1',
            'documentacion': {
                'swagger': request.build_absolute_uri('/api/v1/docs/'),
                'redoc': request.build_absolute_uri('/api/v1/redoc/'),
                'openapi_schema': request.build_absolute_uri('/api/v1/schema/'),
            },
            'endpoints': [
                {'n': 1, 'cliente': 'Sucursal', 'metodo': 'GET', 'url': f'{base}productos/', 'proposito': 'Catálogo de productos disponibles para abastecimiento'},
                {'n': 2, 'cliente': 'Sucursal', 'metodo': 'GET', 'url': f'{base}productos/stock/?sku=<SKU>', 'proposito': 'Consultar stock disponible mediante SKU'},
                {'n': 3, 'cliente': 'Sucursal', 'metodo': 'POST', 'url': f'{base}solicitudes-productos/', 'proposito': 'Registrar una solicitud de productos desde Sucursal'},
                {'n': 4, 'cliente': 'Sucursal', 'metodo': 'GET', 'url': f'{base}solicitudes-productos/<id>/', 'proposito': 'Consultar el estado de una solicitud de reposición'},
                {'n': 5, 'cliente': 'Otra Bodega', 'metodo': 'GET', 'url': f'{base}inventario/', 'proposito': 'Consultar productos y cantidades disponibles en bodega'},
                {'n': 6, 'cliente': 'Otra Bodega', 'metodo': 'POST', 'url': f'{base}transferencias/', 'proposito': 'Registrar solicitud de transferencia entre bodegas'},
                {'n': 7, 'cliente': 'Otra Bodega', 'metodo': 'GET', 'url': f'{base}transferencias/<id>/', 'proposito': 'Consultar estado de una transferencia de productos'},
                {'n': 8, 'cliente': 'Transporte', 'metodo': 'GET', 'url': f'{base}despachos-pendientes/', 'proposito': 'Informar qué productos están preparados para retiro'},
                {'n': 9, 'cliente': 'Transporte', 'metodo': 'POST', 'url': f'{base}confirmaciones-retiro/', 'proposito': 'Registrar confirmación de retiro desde bodega'},
                {'n': 10, 'cliente': 'Sucursal / Otra Bodega', 'metodo': 'POST', 'url': f'{base}confirmaciones-recepcion/', 'proposito': 'Registrar confirmación de recepción de productos'},
            ],
        })


# ─────────────────────────────────────────────────────────────────
# 1. GET /api/v1/productos/  (Sucursal)
# ─────────────────────────────────────────────────────────────────


class ProductoCatalogoListAPIView(GenericAPIView):
    serializer_class = ProductoCatalogoSerializer

    def get_queryset(self):
        qs = (
            Producto.objects.select_related('categoria', 'marca', 'proveedor')
            .filter(activo=True)
            .order_by('categoria__nombre', 'nombre')
        )
        q = (self.request.query_params.get('q') or '').strip()
        categoria = (self.request.query_params.get('categoria') or '').strip()
        marca = (self.request.query_params.get('marca') or '').strip()
        sku = (self.request.query_params.get('sku') or '').strip()

        if q:
            qs = qs.filter(
                Q(nombre__icontains=q) | Q(sku__icontains=q) | Q(descripcion__icontains=q)
            )
        if categoria:
            if categoria.isdigit():
                qs = qs.filter(categoria_id=int(categoria))
            else:
                qs = qs.filter(categoria__slug__iexact=categoria)
        if marca:
            if marca.isdigit():
                qs = qs.filter(marca_id=int(marca))
            else:
                qs = qs.filter(marca__nombre__iexact=marca)
        if sku:
            qs = qs.filter(sku__iexact=sku)

        solo_disponibles = _parse_bool_param(self.request.query_params.get('disponible'))
        if solo_disponibles is True:
            qs = qs.filter(stock__gt=0)
        elif solo_disponibles is False:
            qs = qs.filter(stock__lte=0)
        return qs

    @extend_schema(
        tags=['Sucursal'],
        summary='Catálogo de productos disponibles para abastecimiento',
        parameters=[
            OpenApiParameter('q', OpenApiTypes.STR, description='Búsqueda por nombre, SKU o descripción'),
            OpenApiParameter('categoria', OpenApiTypes.STR, description='ID o slug de categoría'),
            OpenApiParameter('marca', OpenApiTypes.STR, description='ID o nombre de marca'),
            OpenApiParameter('sku', OpenApiTypes.STR, description='Filtro exacto por SKU'),
            OpenApiParameter('disponible', OpenApiTypes.BOOL, description='Filtrar productos con o sin stock'),
        ],
        responses={200: ProductoCatalogoSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        reservado_map = obtener_stock_reservado_map([p.id for p in items])
        serializer = self.get_serializer(items, many=True, context={'reservado_map': reservado_map})
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


# ─────────────────────────────────────────────────────────────────
# 2. GET /api/v1/productos/stock/?sku=...  (Sucursal)
# ─────────────────────────────────────────────────────────────────


class ProductoStockAPIView(APIView):
    @extend_schema(
        tags=['Sucursal'],
        summary='Consultar stock disponible de un producto mediante SKU',
        parameters=[
            OpenApiParameter(
                'sku',
                OpenApiTypes.STR,
                required=True,
                description='Código SKU del producto a consultar',
            ),
        ],
        responses={200: ProductoStockSerializer},
    )
    def get(self, request):
        sku = (request.query_params.get('sku') or '').strip()
        if not sku:
            raise ValidationDomainError(
                'Debe proporcionar el parámetro de consulta "sku".',
                code='missing_sku',
            )

        producto = Producto.objects.filter(sku__iexact=sku, activo=True).first()
        if producto is None:
            return Response(
                {
                    'status_code': 404,
                    'code': 'product_not_found',
                    'detail': f'No existe un producto activo con SKU "{sku}".',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        reservado_map = obtener_stock_reservado_map([producto.id])
        serializer = ProductoStockSerializer(producto, context={'reservado_map': reservado_map})
        return Response(serializer.data, status=status.HTTP_200_OK)


# ─────────────────────────────────────────────────────────────────
# 3 & 4. /api/v1/solicitudes-productos/  (Sucursal)
# ─────────────────────────────────────────────────────────────────


class SolicitudProductosListCreateAPIView(GenericAPIView):
    serializer_class = SolicitudResponseSerializer

    def get_queryset(self):
        qs = (
            Solicitud.objects.select_related(
                'sucursal', 'confirmacion_retiro', 'confirmacion_recepcion'
            )
            .prefetch_related('detalles__producto')
            .order_by('-fecha')
        )
        estado = (self.request.query_params.get('estado') or '').strip().upper()
        sucursal_id = (self.request.query_params.get('sucursal_id') or '').strip()
        if estado:
            qs = qs.filter(estado=estado)
        if sucursal_id.isdigit():
            qs = qs.filter(sucursal_id=int(sucursal_id))
        return qs

    @extend_schema(
        tags=['Sucursal'],
        summary='Listar solicitudes de reposición de sucursales',
        parameters=[
            OpenApiParameter('estado', OpenApiTypes.STR, description='Filtrar por estado (PENDIENTE, APROBADA, PREPARADA, DESPACHADA, RECIBIDA, RECHAZADA)'),
            OpenApiParameter('sucursal_id', OpenApiTypes.INT, description='Filtrar por ID de sucursal'),
        ],
        responses={200: SolicitudResponseSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        serializer = SolicitudResponseSerializer(items, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        tags=['Sucursal'],
        summary='Registrar una solicitud de productos desde Sucursal',
        request=SolicitudCreateSerializer,
        responses={201: SolicitudResponseSerializer},
    )
    def post(self, request):
        input_serializer = SolicitudCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        solicitud = crear_solicitud_sucursal(
            sucursal_id=data['sucursal_id'],
            items=data['items'],
            observacion=data.get('observacion', ''),
            referencia_externa=data.get('referencia_externa', ''),
            usuario=request.user,
        )
        solicitud = (
            Solicitud.objects.select_related(
                'sucursal', 'confirmacion_retiro', 'confirmacion_recepcion'
            )
            .prefetch_related('detalles__producto')
            .get(pk=solicitud.pk)
        )
        return Response(
            SolicitudResponseSerializer(solicitud).data,
            status=status.HTTP_201_CREATED,
        )


class SolicitudProductosDetailAPIView(APIView):
    @extend_schema(
        tags=['Sucursal'],
        summary='Consultar el estado de una solicitud de reposición',
        responses={200: SolicitudResponseSerializer},
    )
    def get(self, request, pk):
        solicitud = get_object_or_404(
            Solicitud.objects.select_related(
                'sucursal', 'confirmacion_retiro', 'confirmacion_recepcion'
            ).prefetch_related('detalles__producto'),
            pk=pk,
        )
        return Response(SolicitudResponseSerializer(solicitud).data, status=status.HTTP_200_OK)


# ─────────────────────────────────────────────────────────────────
# 5. GET /api/v1/inventario/  (Otra Bodega)
# ─────────────────────────────────────────────────────────────────


class InventarioListAPIView(GenericAPIView):
    serializer_class = InventarioProductoSerializer

    def get_queryset(self):
        qs = (
            Producto.objects.select_related('categoria', 'marca')
            .filter(activo=True)
            .order_by('sku')
        )
        sku = (self.request.query_params.get('sku') or '').strip()
        q = (self.request.query_params.get('q') or '').strip()
        categoria = (self.request.query_params.get('categoria') or '').strip()
        solo_disponibles = _parse_bool_param(self.request.query_params.get('solo_disponibles'))

        if sku:
            qs = qs.filter(sku__iexact=sku)
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(sku__icontains=q))
        if categoria:
            if categoria.isdigit():
                qs = qs.filter(categoria_id=int(categoria))
            else:
                qs = qs.filter(categoria__slug__iexact=categoria)
        if solo_disponibles is True:
            qs = qs.filter(stock__gt=0)
        return qs

    @extend_schema(
        tags=['Otra Bodega'],
        summary='Consultar inventario de productos y cantidades disponibles',
        parameters=[
            OpenApiParameter('sku', OpenApiTypes.STR, description='Filtrar por SKU exacto'),
            OpenApiParameter('q', OpenApiTypes.STR, description='Buscar por nombre o SKU'),
            OpenApiParameter('categoria', OpenApiTypes.STR, description='ID o slug de categoría'),
            OpenApiParameter('solo_disponibles', OpenApiTypes.BOOL, description='Si es true, solo productos con stock > 0'),
        ],
        responses={200: InventarioProductoSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        reservado_map = obtener_stock_reservado_map([p.id for p in items])
        serializer = self.get_serializer(items, many=True, context={'reservado_map': reservado_map})
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


# ─────────────────────────────────────────────────────────────────
# 6 & 7. /api/v1/transferencias/  (Otra Bodega)
# ─────────────────────────────────────────────────────────────────


class TransferenciaListCreateAPIView(GenericAPIView):
    serializer_class = TransferenciaResponseSerializer

    def get_queryset(self):
        qs = (
            Transferencia.objects.select_related(
                'bodega_destino', 'confirmacion_retiro', 'confirmacion_recepcion'
            )
            .prefetch_related('detalles__producto')
            .order_by('-fecha')
        )
        estado = (self.request.query_params.get('estado') or '').strip().upper()
        bodega_codigo = (self.request.query_params.get('bodega_codigo') or '').strip()
        if estado:
            qs = qs.filter(estado=estado)
        if bodega_codigo:
            qs = qs.filter(bodega_destino__codigo__iexact=bodega_codigo)
        return qs

    @extend_schema(
        tags=['Otra Bodega'],
        summary='Listar transferencias entre bodegas',
        parameters=[
            OpenApiParameter('estado', OpenApiTypes.STR, description='Filtrar por estado de transferencia'),
            OpenApiParameter('bodega_codigo', OpenApiTypes.STR, description='Filtrar por código de bodega destino'),
        ],
        responses={200: TransferenciaResponseSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        serializer = TransferenciaResponseSerializer(items, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        tags=['Otra Bodega'],
        summary='Registrar solicitud de transferencia de productos entre bodegas',
        request=TransferenciaCreateSerializer,
        responses={201: TransferenciaResponseSerializer},
    )
    def post(self, request):
        input_serializer = TransferenciaCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        transferencia = crear_transferencia_bodega(
            bodega_destino_id=data.get('bodega_destino_id'),
            bodega_destino_codigo=data.get('bodega_destino_codigo', ''),
            items=data['items'],
            observacion=data.get('observacion', ''),
            referencia_externa=data.get('referencia_externa', ''),
            usuario=request.user,
        )
        transferencia = (
            Transferencia.objects.select_related(
                'bodega_destino', 'confirmacion_retiro', 'confirmacion_recepcion'
            )
            .prefetch_related('detalles__producto')
            .get(pk=transferencia.pk)
        )
        return Response(
            TransferenciaResponseSerializer(transferencia).data,
            status=status.HTTP_201_CREATED,
        )


class TransferenciaDetailAPIView(APIView):
    @extend_schema(
        tags=['Otra Bodega'],
        summary='Consultar el estado de una transferencia de productos',
        responses={200: TransferenciaResponseSerializer},
    )
    def get(self, request, pk):
        transferencia = get_object_or_404(
            Transferencia.objects.select_related(
                'bodega_destino', 'confirmacion_retiro', 'confirmacion_recepcion'
            ).prefetch_related('detalles__producto'),
            pk=pk,
        )
        return Response(TransferenciaResponseSerializer(transferencia).data, status=status.HTTP_200_OK)


# ─────────────────────────────────────────────────────────────────
# 8. GET /api/v1/despachos-pendientes/  (Transporte)
# ─────────────────────────────────────────────────────────────────


class DespachosPendientesListAPIView(GenericAPIView):
    serializer_class = DespachoPendienteSerializer

    def _build_despachos(self):
        tipo_filtro = (self.request.query_params.get('tipo') or '').strip().upper()
        destino_filtro = (self.request.query_params.get('destino') or '').strip().lower()

        despachos = []

        if tipo_filtro in ('', 'SOLICITUD'):
            solicitudes = (
                Solicitud.objects.select_related('sucursal')
                .prefetch_related('detalles__producto')
                .filter(estado__in=ESTADOS_LISTOS_RETIRO, confirmacion_retiro__isnull=True)
                .order_by('fecha')
            )
            for sol in solicitudes:
                if destino_filtro and (
                    destino_filtro not in sol.sucursal.nombre.lower()
                    and destino_filtro not in sol.sucursal.ciudad.lower()
                ):
                    continue
                items = [
                    {
                        'sku': det.producto.sku,
                        'nombre': det.producto.nombre,
                        'cantidad': det.cantidad,
                    }
                    for det in sol.detalles.all()
                ]
                despachos.append({
                    'codigo_despacho': f'SOL-{sol.pk}',
                    'tipo_orden': 'SOLICITUD',
                    'orden_id': sol.pk,
                    'estado': sol.estado,
                    'estado_display': sol.get_estado_display(),
                    'fecha_solicitud': sol.fecha,
                    'destino': {
                        'tipo': 'SUCURSAL',
                        'id': sol.sucursal.pk,
                        'nombre': sol.sucursal.nombre,
                        'codigo': '',
                        'direccion': sol.sucursal.direccion,
                        'ciudad': sol.sucursal.ciudad,
                        'encargado': sol.sucursal.encargado,
                        'telefono': sol.sucursal.telefono,
                    },
                    'total_unidades': sum(i['cantidad'] for i in items),
                    'items': items,
                    'observacion': sol.observacion,
                })

        if tipo_filtro in ('', 'TRANSFERENCIA'):
            transferencias = (
                Transferencia.objects.select_related('bodega_destino')
                .prefetch_related('detalles__producto')
                .filter(estado__in=ESTADOS_LISTOS_RETIRO, confirmacion_retiro__isnull=True)
                .order_by('fecha')
            )
            for trf in transferencias:
                if destino_filtro and (
                    destino_filtro not in trf.bodega_destino.nombre.lower()
                    and destino_filtro not in trf.bodega_destino.ciudad.lower()
                ):
                    continue
                items = [
                    {
                        'sku': det.producto.sku,
                        'nombre': det.producto.nombre,
                        'cantidad': det.cantidad,
                    }
                    for det in trf.detalles.all()
                ]
                despachos.append({
                    'codigo_despacho': f'TRF-{trf.pk}',
                    'tipo_orden': 'TRANSFERENCIA',
                    'orden_id': trf.pk,
                    'estado': trf.estado,
                    'estado_display': trf.get_estado_display(),
                    'fecha_solicitud': trf.fecha,
                    'destino': {
                        'tipo': 'BODEGA',
                        'id': trf.bodega_destino.pk,
                        'nombre': trf.bodega_destino.nombre,
                        'codigo': trf.bodega_destino.codigo,
                        'direccion': trf.bodega_destino.direccion,
                        'ciudad': trf.bodega_destino.ciudad,
                        'encargado': trf.bodega_destino.encargado,
                        'telefono': trf.bodega_destino.telefono,
                    },
                    'total_unidades': sum(i['cantidad'] for i in items),
                    'items': items,
                    'observacion': trf.observacion,
                })

        despachos.sort(key=lambda d: d['fecha_solicitud'])
        return despachos

    @extend_schema(
        tags=['Transporte'],
        summary='Informar qué productos están preparados para retiro',
        parameters=[
            OpenApiParameter('tipo', OpenApiTypes.STR, description='Filtrar por SOLICITUD o TRANSFERENCIA'),
            OpenApiParameter('destino', OpenApiTypes.STR, description='Filtrar por nombre o ciudad de destino'),
        ],
        responses={200: DespachoPendienteSerializer(many=True)},
    )
    def get(self, request):
        despachos = self._build_despachos()
        page = self.paginate_queryset(despachos)
        if page is not None:
            serializer = DespachoPendienteSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = DespachoPendienteSerializer(despachos, many=True)
        return Response(serializer.data)


# ─────────────────────────────────────────────────────────────────
# 9. POST /api/v1/confirmaciones-retiro/  (Transporte)
# ─────────────────────────────────────────────────────────────────


class ConfirmacionRetiroListCreateAPIView(GenericAPIView):
    serializer_class = ConfirmacionRetiroSerializer

    def get_queryset(self):
        return ConfirmacionRetiro.objects.order_by('-fecha_retiro')

    @extend_schema(
        tags=['Transporte'],
        summary='Listar confirmaciones de retiro registradas',
        responses={200: ConfirmacionRetiroSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        serializer = ConfirmacionRetiroSerializer(items, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        tags=['Transporte'],
        summary='Registrar confirmación de retiro de productos desde bodega',
        request=ConfirmacionRetiroCreateSerializer,
        responses={201: ConfirmacionRetiroSerializer},
    )
    def post(self, request):
        input_serializer = ConfirmacionRetiroCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        confirmacion, orden, movimientos = registrar_confirmacion_retiro(
            tipo_orden=data['tipo_orden'],
            orden_id=data['orden_id'],
            empresa_transporte=data['empresa_transporte'],
            codigo_despacho=data.get('codigo_despacho', ''),
            patente_vehiculo=data.get('patente_vehiculo', ''),
            nombre_conductor=data.get('nombre_conductor', ''),
            rut_conductor=data.get('rut_conductor', ''),
            observacion=data.get('observacion', ''),
            usuario=request.user,
        )
        payload = ConfirmacionRetiroSerializer(confirmacion).data
        payload['estado_orden'] = orden.estado
        payload['movimientos_egreso_generados'] = len(movimientos)
        return Response(payload, status=status.HTTP_201_CREATED)


# ─────────────────────────────────────────────────────────────────
# 10. POST /api/v1/confirmaciones-recepcion/  (Sucursal / Otra Bodega)
# ─────────────────────────────────────────────────────────────────


class ConfirmacionRecepcionListCreateAPIView(GenericAPIView):
    serializer_class = ConfirmacionRecepcionSerializer

    def get_queryset(self):
        return ConfirmacionRecepcion.objects.order_by('-fecha_recepcion')

    @extend_schema(
        tags=['Recepción'],
        summary='Listar confirmaciones de recepción registradas',
        responses={200: ConfirmacionRecepcionSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        items = page if page is not None else list(queryset)
        serializer = ConfirmacionRecepcionSerializer(items, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        tags=['Recepción'],
        summary='Registrar confirmación de recepción de productos transferidos o despachados',
        request=ConfirmacionRecepcionCreateSerializer,
        responses={201: ConfirmacionRecepcionSerializer},
    )
    def post(self, request):
        input_serializer = ConfirmacionRecepcionCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        confirmacion, orden = registrar_confirmacion_recepcion(
            tipo_orden=data['tipo_orden'],
            orden_id=data['orden_id'],
            recibido_por=data['recibido_por'],
            conformidad=data.get('conformidad', 'COMPLETA'),
            observacion=data.get('observacion', ''),
        )
        payload = ConfirmacionRecepcionSerializer(confirmacion).data
        payload['estado_orden'] = orden.estado
        return Response(payload, status=status.HTTP_201_CREATED)


# ─────────────────────────────────────────────────────────────────
# CATÁLOGOS AUXILIARES PARA CLIENTES (SUCURSALES Y BODEGAS EXTERNAS)
# ─────────────────────────────────────────────────────────────────


class SucursalActivaListAPIView(APIView):
    @extend_schema(
        tags=['Sucursal'],
        summary='Listar sucursales activas habilitadas para solicitudes',
        responses={200: SucursalResumenSerializer(many=True)},
    )
    def get(self, request):
        sucursales = Sucursal.objects.filter(activa=True).order_by('nombre')
        return Response(SucursalResumenSerializer(sucursales, many=True).data)


class BodegaExternaActivaListAPIView(APIView):
    @extend_schema(
        tags=['Otra Bodega'],
        summary='Listar bodegas externas activas habilitadas para transferencias',
        responses={200: BodegaExternaResumenSerializer(many=True)},
    )
    def get(self, request):
        bodegas = BodegaExterna.objects.filter(activa=True).order_by('nombre')
        return Response(BodegaExternaResumenSerializer(bodegas, many=True).data)
