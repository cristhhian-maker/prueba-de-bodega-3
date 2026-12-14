from django.db import transaction
from rest_framework import serializers

from .models import (
    Categoria,
    DetalleSolicitud,
    Marca,
    Producto,
    Proveedor,
    Solicitud,
    Sucursal,
)


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ['id', 'nombre', 'descripcion', 'slug']


class MarcaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Marca
        fields = ['id', 'nombre', 'pais_origen']


class ProveedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proveedor
        fields = [
            'id',
            'nombre',
            'rut',
            'contacto',
            'email',
            'telefono',
            'direccion',
            'activo',
        ]


class ProductoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.CharField(source='categoria.nombre', read_only=True)
    marca_nombre = serializers.CharField(source='marca.nombre', read_only=True)
    proveedor_nombre = serializers.CharField(
        source='proveedor.nombre', read_only=True, allow_null=True
    )
    stock_reservado = serializers.IntegerField(read_only=True)
    stock_disponible = serializers.IntegerField(read_only=True)
    estado_stock = serializers.CharField(read_only=True)

    class Meta:
        model = Producto
        fields = [
            'id',
            'sku',
            'nombre',
            'descripcion',
            'categoria',
            'categoria_nombre',
            'marca',
            'marca_nombre',
            'proveedor',
            'proveedor_nombre',
            'precio',
            'stock',
            'stock_reservado',
            'stock_disponible',
            'stock_minimo',
            'estado_stock',
            'imagen',
            'activo',
            'fecha_creacion',
            'fecha_actualizacion',
        ]
        read_only_fields = ['fecha_creacion', 'fecha_actualizacion']


class SucursalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sucursal
        fields = [
            'id',
            'nombre',
            'direccion',
            'ciudad',
            'telefono',
            'email',
            'encargado',
            'activa',
        ]


class DetalleSolicitudNestedSerializer(serializers.ModelSerializer):
    """Serializador anidado para crear/leer ítems dentro de una Solicitud."""

    producto_sku = serializers.CharField(source='producto.sku', read_only=True)
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    producto_precio = serializers.DecimalField(
        source='producto.precio', max_digits=12, decimal_places=0, read_only=True
    )
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=0, read_only=True)

    class Meta:
        model = DetalleSolicitud
        fields = [
            'id',
            'producto',
            'producto_sku',
            'producto_nombre',
            'producto_precio',
            'cantidad',
            'subtotal',
        ]


class DetalleSolicitudSerializer(serializers.ModelSerializer):
    """Serializador completo para el recurso independiente DetalleSolicitud."""

    producto_sku = serializers.CharField(source='producto.sku', read_only=True)
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    producto_precio = serializers.DecimalField(
        source='producto.precio', max_digits=12, decimal_places=0, read_only=True
    )
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=0, read_only=True)

    class Meta:
        model = DetalleSolicitud
        fields = [
            'id',
            'solicitud',
            'producto',
            'producto_sku',
            'producto_nombre',
            'producto_precio',
            'cantidad',
            'subtotal',
        ]


class SolicitudSerializer(serializers.ModelSerializer):
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    usuario_username = serializers.CharField(
        source='usuario.username', read_only=True, allow_null=True
    )
    total_productos = serializers.IntegerField(read_only=True)
    detalles = DetalleSolicitudNestedSerializer(many=True)

    class Meta:
        model = Solicitud
        fields = [
            'id',
            'sucursal',
            'sucursal_nombre',
            'fecha',
            'fecha_actualizacion',
            'estado',
            'estado_display',
            'observacion',
            'referencia_externa',
            'usuario',
            'usuario_username',
            'total_productos',
            'detalles',
        ]
        read_only_fields = ['fecha', 'fecha_actualizacion']

    def validate_detalles(self, value):
        if not value:
            raise serializers.ValidationError(
                'Debe incluir al menos un ítem en la lista "detalles".'
            )
        productos_vistos = set()
        for item in value:
            prod_id = item['producto'].id
            if prod_id in productos_vistos:
                raise serializers.ValidationError(
                    f'El producto "{item["producto"].sku}" está duplicado en los detalles.'
                )
            productos_vistos.add(prod_id)
        return value

    def create(self, validated_data):
        detalles_data = validated_data.pop('detalles')
        with transaction.atomic():
            solicitud = Solicitud.objects.create(**validated_data)
            DetalleSolicitud.objects.bulk_create([
                DetalleSolicitud(solicitud=solicitud, **detalle)
                for detalle in detalles_data
            ])
        return solicitud

    def update(self, instance, validated_data):
        detalles_data = validated_data.pop('detalles', None)
        with transaction.atomic():
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()

            if detalles_data is not None:
                instance.detalles.all().delete()
                DetalleSolicitud.objects.bulk_create([
                    DetalleSolicitud(solicitud=instance, **detalle)
                    for detalle in detalles_data
                ])
        return instance
