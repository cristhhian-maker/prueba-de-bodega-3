from django.contrib import admin
from .models import (
    BodegaExterna,
    Categoria,
    ConfirmacionRecepcion,
    ConfirmacionRetiro,
    DetalleSolicitud,
    DetalleTransferencia,
    Marca,
    MovimientoStock,
    Producto,
    Proveedor,
    Solicitud,
    Sucursal,
    Transferencia,
)


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'slug')
    prepopulated_fields = {'slug': ('nombre',)}
    search_fields = ('nombre',)


@admin.register(Marca)
class MarcaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'pais_origen')
    search_fields = ('nombre', 'pais_origen')


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'rut', 'contacto', 'telefono', 'email', 'activo')
    list_filter = ('activo',)
    search_fields = ('nombre', 'rut', 'contacto')


@admin.register(Sucursal)
class SucursalAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'ciudad', 'encargado', 'telefono', 'activa')
    list_filter = ('activa', 'ciudad')
    search_fields = ('nombre', 'ciudad', 'encargado')


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('sku', 'nombre', 'categoria', 'marca', 'proveedor', 'precio', 'stock', 'stock_minimo', 'estado_stock', 'activo')
    list_filter = ('categoria', 'marca', 'proveedor', 'activo')
    search_fields = ('sku', 'nombre', 'descripcion')
    list_editable = ('precio', 'stock', 'stock_minimo', 'activo')


class DetalleSolicitudInline(admin.TabularInline):
    model = DetalleSolicitud
    extra = 1


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ('id', 'sucursal', 'fecha', 'estado', 'usuario')
    list_filter = ('estado', 'fecha', 'sucursal')
    search_fields = ('sucursal__nombre', 'observacion')
    inlines = [DetalleSolicitudInline]


@admin.register(MovimientoStock)
class MovimientoStockAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'tipo', 'producto', 'cantidad', 'motivo', 'usuario', 'solicitud', 'transferencia')
    list_filter = ('tipo', 'fecha')
    search_fields = ('producto__nombre', 'producto__sku', 'motivo')


@admin.register(BodegaExterna)
class BodegaExternaAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'ciudad', 'encargado', 'telefono', 'activa')
    list_filter = ('activa', 'ciudad')
    search_fields = ('codigo', 'nombre', 'ciudad', 'encargado')


class DetalleTransferenciaInline(admin.TabularInline):
    model = DetalleTransferencia
    extra = 1


@admin.register(Transferencia)
class TransferenciaAdmin(admin.ModelAdmin):
    list_display = ('id', 'bodega_destino', 'fecha', 'estado', 'referencia_externa', 'usuario')
    list_filter = ('estado', 'fecha', 'bodega_destino')
    search_fields = ('bodega_destino__nombre', 'bodega_destino__codigo', 'referencia_externa', 'observacion')
    inlines = [DetalleTransferenciaInline]


@admin.register(ConfirmacionRetiro)
class ConfirmacionRetiroAdmin(admin.ModelAdmin):
    list_display = ('id', 'tipo_orden', 'solicitud', 'transferencia', 'empresa_transporte', 'codigo_despacho', 'fecha_retiro')
    list_filter = ('tipo_orden', 'fecha_retiro')
    search_fields = ('empresa_transporte', 'codigo_despacho', 'patente_vehiculo', 'nombre_conductor')


@admin.register(ConfirmacionRecepcion)
class ConfirmacionRecepcionAdmin(admin.ModelAdmin):
    list_display = ('id', 'tipo_orden', 'solicitud', 'transferencia', 'recibido_por', 'conformidad', 'fecha_recepcion')
    list_filter = ('tipo_orden', 'conformidad', 'fecha_recepcion')
    search_fields = ('recibido_por', 'observacion')
