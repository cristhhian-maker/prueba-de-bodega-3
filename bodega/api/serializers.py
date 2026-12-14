from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from bodega.models import (
    BodegaExterna,
    Categoria,
    ConfirmacionRecepcion,
    ConfirmacionRetiro,
    DetalleSolicitud,
    DetalleTransferencia,
    Marca,
    Producto,
    Proveedor,
    Solicitud,
    Sucursal,
    Transferencia,
)


# ─────────────────────────────────────────────────────────────────
# CATÁLOGO, STOCK E INVENTARIO (ENDPOINTS 1, 2, 5)
# ─────────────────────────────────────────────────────────────────


class CategoriaResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ['id', 'nombre', 'slug']


class MarcaResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Marca
        fields = ['id', 'nombre', 'pais_origen']


class ProveedorResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proveedor
        fields = ['id', 'nombre']


class _StockCalculadoMixin(serializers.Serializer):
    stock_reservado = serializers.SerializerMethodField()
    stock_disponible = serializers.SerializerMethodField()
    disponible = serializers.SerializerMethodField()

    def _get_reservado(self, obj):
        reservado_map = self.context.get('reservado_map')
        if reservado_map is not None:
            return reservado_map.get(obj.id, 0)
        return obj.stock_reservado

    @extend_schema_field(serializers.IntegerField())
    def get_stock_reservado(self, obj):
        return self._get_reservado(obj)

    @extend_schema_field(serializers.IntegerField())
    def get_stock_disponible(self, obj):
        return max(0, obj.stock - self._get_reservado(obj))

    @extend_schema_field(serializers.BooleanField())
    def get_disponible(self, obj):
        return self.get_stock_disponible(obj) > 0


class ProductoCatalogoSerializer(_StockCalculadoMixin, serializers.ModelSerializer):
    """Endpoint 1: Catálogo de productos disponibles para abastecimiento (Sucursal)."""

    categoria = CategoriaResumenSerializer(read_only=True)
    marca = MarcaResumenSerializer(read_only=True)
    proveedor = ProveedorResumenSerializer(read_only=True)
    precio = serializers.IntegerField()

    class Meta:
        model = Producto
        fields = [
            'id',
            'sku',
            'nombre',
            'descripcion',
            'categoria',
            'marca',
            'proveedor',
            'precio',
            'stock',
            'stock_reservado',
            'stock_disponible',
            'stock_minimo',
            'estado_stock',
            'disponible',
            'activo',
            'fecha_actualizacion',
        ]


class ProductoStockSerializer(_StockCalculadoMixin, serializers.ModelSerializer):
    """Endpoint 2: Consulta puntual de stock por SKU (Sucursal)."""

    stock_fisico = serializers.IntegerField(source='stock', read_only=True)
    precio = serializers.IntegerField()

    class Meta:
        model = Producto
        fields = [
            'id',
            'sku',
            'nombre',
            'precio',
            'stock_fisico',
            'stock_reservado',
            'stock_disponible',
            'stock_minimo',
            'estado_stock',
            'disponible',
            'activo',
            'fecha_actualizacion',
        ]


class InventarioProductoSerializer(_StockCalculadoMixin, serializers.ModelSerializer):
    """Endpoint 5: Visibilidad de inventario para Otra Bodega."""

    categoria = serializers.CharField(source='categoria.nombre', read_only=True)
    marca = serializers.CharField(source='marca.nombre', read_only=True)
    stock_fisico = serializers.IntegerField(source='stock', read_only=True)

    class Meta:
        model = Producto
        fields = [
            'id',
            'sku',
            'nombre',
            'categoria',
            'marca',
            'stock_fisico',
            'stock_reservado',
            'stock_disponible',
            'stock_minimo',
            'estado_stock',
            'disponible',
            'activo',
            'fecha_actualizacion',
        ]


# ─────────────────────────────────────────────────────────────────
# CONFIRMACIONES DE RETIRO Y RECEPCIÓN (ENDPOINTS 9 Y 10)
# ─────────────────────────────────────────────────────────────────


class ConfirmacionRetiroCreateSerializer(serializers.Serializer):
    """Payload de entrada para confirmar retiro por Transporte."""

    tipo_orden = serializers.ChoiceField(
        choices=[('SOLICITUD', 'Solicitud de Sucursal'), ('TRANSFERENCIA', 'Transferencia entre Bodegas')],
        help_text='Tipo de orden a retirar: SOLICITUD o TRANSFERENCIA.',
    )
    orden_id = serializers.IntegerField(min_value=1, help_text='ID de la solicitud o transferencia.')
    empresa_transporte = serializers.CharField(max_length=150, help_text='Nombre de la empresa de transporte.')
    codigo_despacho = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    patente_vehiculo = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    nombre_conductor = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    rut_conductor = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    observacion = serializers.CharField(required=False, allow_blank=True, default='')


class ConfirmacionRetiroSerializer(serializers.ModelSerializer):
    orden_id = serializers.SerializerMethodField()

    class Meta:
        model = ConfirmacionRetiro
        fields = [
            'id',
            'tipo_orden',
            'orden_id',
            'empresa_transporte',
            'codigo_despacho',
            'patente_vehiculo',
            'nombre_conductor',
            'rut_conductor',
            'observacion',
            'fecha_retiro',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_orden_id(self, obj):
        return obj.solicitud_id if obj.tipo_orden == 'SOLICITUD' else obj.transferencia_id


class ConfirmacionRecepcionCreateSerializer(serializers.Serializer):
    """Payload de entrada para confirmar recepción por Sucursal u Otra Bodega."""

    tipo_orden = serializers.ChoiceField(
        choices=[('SOLICITUD', 'Solicitud de Sucursal'), ('TRANSFERENCIA', 'Transferencia entre Bodegas')],
        help_text='Tipo de orden recibida: SOLICITUD o TRANSFERENCIA.',
    )
    orden_id = serializers.IntegerField(min_value=1, help_text='ID de la solicitud o transferencia.')
    recibido_por = serializers.CharField(max_length=120, help_text='Nombre de quien recepciona en destino.')
    conformidad = serializers.ChoiceField(
        choices=ConfirmacionRecepcion.CONFORMIDAD_CHOICES,
        required=False,
        default='COMPLETA',
    )
    observacion = serializers.CharField(required=False, allow_blank=True, default='')


class ConfirmacionRecepcionSerializer(serializers.ModelSerializer):
    orden_id = serializers.SerializerMethodField()
    conformidad_display = serializers.CharField(source='get_conformidad_display', read_only=True)

    class Meta:
        model = ConfirmacionRecepcion
        fields = [
            'id',
            'tipo_orden',
            'orden_id',
            'recibido_por',
            'conformidad',
            'conformidad_display',
            'observacion',
            'fecha_recepcion',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_orden_id(self, obj):
        return obj.solicitud_id if obj.tipo_orden == 'SOLICITUD' else obj.transferencia_id


# ─────────────────────────────────────────────────────────────────
# SOLICITUDES DE SUCURSAL (ENDPOINTS 3 Y 4)
# ─────────────────────────────────────────────────────────────────


class ItemSolicitudInputSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=50, help_text='Código SKU del producto.')
    cantidad = serializers.IntegerField(min_value=1, help_text='Cantidad solicitada (entero >= 1).')


class SolicitudCreateSerializer(serializers.Serializer):
    sucursal_id = serializers.IntegerField(min_value=1, help_text='ID de la sucursal solicitante.')
    observacion = serializers.CharField(required=False, allow_blank=True, default='')
    referencia_externa = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    items = ItemSolicitudInputSerializer(many=True, allow_empty=False)


class SucursalResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sucursal
        fields = ['id', 'nombre', 'ciudad', 'direccion', 'encargado', 'telefono']


class DetalleSolicitudResponseSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source='producto.sku', read_only=True)
    nombre = serializers.CharField(source='producto.nombre', read_only=True)
    precio_unitario = serializers.IntegerField(source='producto.precio', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = DetalleSolicitud
        fields = ['sku', 'nombre', 'cantidad', 'precio_unitario', 'subtotal']

    @extend_schema_field(serializers.IntegerField())
    def get_subtotal(self, obj):
        return int(obj.subtotal)


class SolicitudResponseSerializer(serializers.ModelSerializer):
    sucursal = SucursalResumenSerializer(read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    items = DetalleSolicitudResponseSerializer(source='detalles', many=True, read_only=True)
    total_unidades = serializers.SerializerMethodField()
    total_valor = serializers.SerializerMethodField()
    retiro = serializers.SerializerMethodField()
    recepcion = serializers.SerializerMethodField()

    class Meta:
        model = Solicitud
        fields = [
            'id',
            'sucursal',
            'estado',
            'estado_display',
            'fecha',
            'fecha_actualizacion',
            'observacion',
            'referencia_externa',
            'total_unidades',
            'total_valor',
            'items',
            'retiro',
            'recepcion',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_total_unidades(self, obj):
        return sum(d.cantidad for d in obj.detalles.all())

    @extend_schema_field(serializers.IntegerField())
    def get_total_valor(self, obj):
        return int(sum(d.subtotal for d in obj.detalles.all()))

    @extend_schema_field(ConfirmacionRetiroSerializer(allow_null=True))
    def get_retiro(self, obj):
        retiro = getattr(obj, 'confirmacion_retiro', None)
        return ConfirmacionRetiroSerializer(retiro).data if retiro else None

    @extend_schema_field(ConfirmacionRecepcionSerializer(allow_null=True))
    def get_recepcion(self, obj):
        recepcion = getattr(obj, 'confirmacion_recepcion', None)
        return ConfirmacionRecepcionSerializer(recepcion).data if recepcion else None


# ─────────────────────────────────────────────────────────────────
# TRANSFERENCIAS ENTRE BODEGAS (ENDPOINTS 6 Y 7)
# ─────────────────────────────────────────────────────────────────


class BodegaExternaResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = BodegaExterna
        fields = ['id', 'codigo', 'nombre', 'ciudad', 'direccion', 'encargado', 'telefono']


class TransferenciaCreateSerializer(serializers.Serializer):
    bodega_destino_id = serializers.IntegerField(
        min_value=1, required=False, allow_null=True,
        help_text='ID de la bodega destino (opcional si se envía bodega_destino_codigo).',
    )
    bodega_destino_codigo = serializers.CharField(
        max_length=30, required=False, allow_blank=True, default='',
        help_text='Código único de la bodega destino (ej: BOD-NORTE).',
    )
    observacion = serializers.CharField(required=False, allow_blank=True, default='')
    referencia_externa = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    items = ItemSolicitudInputSerializer(many=True, allow_empty=False)

    def validate(self, attrs):
        if not attrs.get('bodega_destino_id') and not (attrs.get('bodega_destino_codigo') or '').strip():
            raise serializers.ValidationError(
                'Debe proporcionar "bodega_destino_id" o "bodega_destino_codigo".'
            )
        return attrs


class DetalleTransferenciaResponseSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source='producto.sku', read_only=True)
    nombre = serializers.CharField(source='producto.nombre', read_only=True)
    precio_unitario = serializers.IntegerField(source='producto.precio', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = DetalleTransferencia
        fields = ['sku', 'nombre', 'cantidad', 'precio_unitario', 'subtotal']

    @extend_schema_field(serializers.IntegerField())
    def get_subtotal(self, obj):
        return int(obj.subtotal)


class TransferenciaResponseSerializer(serializers.ModelSerializer):
    bodega_destino = BodegaExternaResumenSerializer(read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    items = DetalleTransferenciaResponseSerializer(source='detalles', many=True, read_only=True)
    total_unidades = serializers.SerializerMethodField()
    total_valor = serializers.SerializerMethodField()
    retiro = serializers.SerializerMethodField()
    recepcion = serializers.SerializerMethodField()

    class Meta:
        model = Transferencia
        fields = [
            'id',
            'bodega_destino',
            'estado',
            'estado_display',
            'fecha',
            'fecha_actualizacion',
            'observacion',
            'referencia_externa',
            'total_unidades',
            'total_valor',
            'items',
            'retiro',
            'recepcion',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_total_unidades(self, obj):
        return sum(d.cantidad for d in obj.detalles.all())

    @extend_schema_field(serializers.IntegerField())
    def get_total_valor(self, obj):
        return int(sum(d.subtotal for d in obj.detalles.all()))

    @extend_schema_field(ConfirmacionRetiroSerializer(allow_null=True))
    def get_retiro(self, obj):
        retiro = getattr(obj, 'confirmacion_retiro', None)
        return ConfirmacionRetiroSerializer(retiro).data if retiro else None

    @extend_schema_field(ConfirmacionRecepcionSerializer(allow_null=True))
    def get_recepcion(self, obj):
        recepcion = getattr(obj, 'confirmacion_recepcion', None)
        return ConfirmacionRecepcionSerializer(recepcion).data if recepcion else None


# ─────────────────────────────────────────────────────────────────
# DESPACHOS PENDIENTES PARA TRANSPORTE (ENDPOINT 8)
# ─────────────────────────────────────────────────────────────────


class DestinoDespachoSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=['SUCURSAL', 'BODEGA'])
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    codigo = serializers.CharField(required=False, allow_blank=True)
    direccion = serializers.CharField(allow_blank=True)
    ciudad = serializers.CharField(allow_blank=True)
    encargado = serializers.CharField(allow_blank=True)
    telefono = serializers.CharField(allow_blank=True)


class ItemDespachoSerializer(serializers.Serializer):
    sku = serializers.CharField()
    nombre = serializers.CharField()
    cantidad = serializers.IntegerField()


class DespachoPendienteSerializer(serializers.Serializer):
    codigo_despacho = serializers.CharField()
    tipo_orden = serializers.ChoiceField(choices=['SOLICITUD', 'TRANSFERENCIA'])
    orden_id = serializers.IntegerField()
    estado = serializers.CharField()
    estado_display = serializers.CharField()
    fecha_solicitud = serializers.DateTimeField()
    destino = DestinoDespachoSerializer()
    total_unidades = serializers.IntegerField()
    items = ItemDespachoSerializer(many=True)
    observacion = serializers.CharField(allow_blank=True)
