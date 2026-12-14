from collections import defaultdict
from django.db import transaction
from django.db.models import Sum

from .models import (
    BodegaExterna,
    ConfirmacionRecepcion,
    ConfirmacionRetiro,
    DetalleSolicitud,
    DetalleTransferencia,
    ESTADOS_LISTOS_RETIRO,
    ESTADOS_RESERVA_STOCK,
    MovimientoStock,
    Producto,
    Solicitud,
    Sucursal,
    Transferencia,
)


# ─────────────────────────────────────────────────────────────────
# EXCEPCIONES DE DOMINIO
# ─────────────────────────────────────────────────────────────────


class DomainError(Exception):
    """Error base de reglas de negocio de Bodega."""

    status_code = 400
    code = 'domain_error'

    def __init__(self, detail, code=None, errors=None, status_code=None):
        super().__init__(detail)
        self.detail = detail
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.errors = errors


class NotFoundError(DomainError):
    status_code = 404
    code = 'not_found'


class ConflictError(DomainError):
    status_code = 409
    code = 'conflict'


class ValidationDomainError(DomainError):
    status_code = 400
    code = 'validation_error'


# ─────────────────────────────────────────────────────────────────
# CONSULTA DE RESERVAS Y STOCK DISPONIBLE
# ─────────────────────────────────────────────────────────────────


def obtener_stock_reservado_map(producto_ids=None):
    """
    Retorna un diccionario {producto_id: cantidad_reservada} sumando
    solicitudes y transferencias en estados que comprometen stock.
    """
    sol_qs = DetalleSolicitud.objects.filter(
        solicitud__estado__in=ESTADOS_RESERVA_STOCK
    )
    trf_qs = DetalleTransferencia.objects.filter(
        transferencia__estado__in=ESTADOS_RESERVA_STOCK
    )
    if producto_ids is not None:
        ids = list(producto_ids)
        if not ids:
            return {}
        sol_qs = sol_qs.filter(producto_id__in=ids)
        trf_qs = trf_qs.filter(producto_id__in=ids)

    reservado = defaultdict(int)
    for row in sol_qs.values('producto_id').annotate(total=Sum('cantidad')):
        reservado[row['producto_id']] += row['total'] or 0
    for row in trf_qs.values('producto_id').annotate(total=Sum('cantidad')):
        reservado[row['producto_id']] += row['total'] or 0
    return dict(reservado)


def _normalizar_y_validar_items(items):
    """Valida que los ítems no vengan vacíos, tengan cantidad >= 1 y sin SKUs duplicados."""
    if not items:
        raise ValidationDomainError(
            'Debe incluir al menos un producto en el detalle.',
            code='empty_items',
        )

    skus_vistos = set()
    normalizados = []
    for item in items:
        sku = (item.get('sku') or '').strip()
        if not sku:
            raise ValidationDomainError(
                'Cada ítem debe especificar un SKU válido.',
                code='invalid_sku',
            )
        sku_upper = sku.upper()
        if sku_upper in skus_vistos:
            raise ValidationDomainError(
                f'El SKU "{sku}" está duplicado en la solicitud. Agrupe las cantidades.',
                code='duplicate_sku',
            )
        cantidad = item.get('cantidad')
        if not isinstance(cantidad, int) or cantidad < 1:
            raise ValidationDomainError(
                f'La cantidad para el SKU "{sku}" debe ser un entero mayor o igual a 1.',
                code='invalid_quantity',
            )
        skus_vistos.add(sku_upper)
        normalizados.append({'sku': sku, 'cantidad': cantidad})
    return normalizados


def _bloquear_y_validar_productos(items_normalizados):
    """
    Bloquea los productos solicitados en orden ascendente de PK (evita deadlocks)
    y verifica existencia, estado activo y stock disponible suficiente.
    """
    skus_solicitados = [item['sku'] for item in items_normalizados]
    productos_encontrados = list(
        Producto.objects.select_for_update()
        .filter(sku__in=skus_solicitados)
        .order_by('id')
    )
    # Fallback case-insensitive si algún cliente envió el SKU en minúsculas
    mapa_productos = {p.sku.upper(): p for p in productos_encontrados}
    if len(mapa_productos) < len(skus_solicitados):
        faltantes_ci = [s for s in skus_solicitados if s.upper() not in mapa_productos]
        for sku_ci in faltantes_ci:
            prod = Producto.objects.select_for_update().filter(sku__iexact=sku_ci).first()
            if prod is not None:
                mapa_productos[prod.sku.upper()] = prod

    no_encontrados = []
    inactivos = []
    for item in items_normalizados:
        prod = mapa_productos.get(item['sku'].upper())
        if prod is None:
            no_encontrados.append(item['sku'])
        elif not prod.activo:
            inactivos.append(prod.sku)

    if no_encontrados:
        raise NotFoundError(
            f'No se encontraron productos para los SKU: {", ".join(no_encontrados)}.',
            code='product_not_found',
            errors={'skus_no_encontrados': no_encontrados},
        )
    if inactivos:
        raise ConflictError(
            f'Los siguientes productos no están activos para abastecimiento: {", ".join(inactivos)}.',
            code='inactive_product',
            errors={'skus_inactivos': inactivos},
        )

    reservado_map = obtener_stock_reservado_map([p.id for p in mapa_productos.values()])
    errores_stock = []
    lineas = []
    for item in items_normalizados:
        prod = mapa_productos[item['sku'].upper()]
        reservado = reservado_map.get(prod.id, 0)
        disponible = max(0, prod.stock - reservado)
        if item['cantidad'] > disponible:
            errores_stock.append({
                'sku': prod.sku,
                'nombre': prod.nombre,
                'solicitado': item['cantidad'],
                'stock_fisico': prod.stock,
                'stock_reservado': reservado,
                'stock_disponible': disponible,
            })
        lineas.append((prod, item['cantidad']))

    if errores_stock:
        raise ConflictError(
            'Stock disponible insuficiente para uno o más productos solicitados.',
            code='insufficient_stock',
            errors={'productos_sin_stock': errores_stock},
        )

    return lineas


# ─────────────────────────────────────────────────────────────────
# SOLICITUDES DE SUCURSAL (ENDPOINTS 3 Y 4)
# ─────────────────────────────────────────────────────────────────


@transaction.atomic
def crear_solicitud_sucursal(
    *,
    sucursal_id,
    items,
    observacion='',
    referencia_externa='',
    usuario=None,
    estado_inicial='PREPARADA',
):
    """
    Crea una solicitud de reposición para una sucursal validando stock disponible
    de forma atómica y reservando las unidades en estado PREPARADA.
    """
    try:
        sucursal = Sucursal.objects.get(pk=sucursal_id)
    except Sucursal.DoesNotExist:
        raise NotFoundError(
            f'No existe la sucursal con ID {sucursal_id}.',
            code='sucursal_not_found',
        )

    if not sucursal.activa:
        raise ConflictError(
            f'La sucursal "{sucursal.nombre}" se encuentra inactiva.',
            code='inactive_sucursal',
        )

    ref = (referencia_externa or '').strip()
    if ref and Solicitud.objects.filter(sucursal=sucursal, referencia_externa=ref).exists():
        raise ConflictError(
            f'Ya existe una solicitud registrada con referencia externa "{ref}" para esta sucursal.',
            code='duplicate_reference',
        )

    items_norm = _normalizar_y_validar_items(items)
    lineas = _bloquear_y_validar_productos(items_norm)

    solicitud = Solicitud.objects.create(
        sucursal=sucursal,
        estado=estado_inicial,
        observacion=(observacion or '').strip(),
        referencia_externa=ref,
        usuario=usuario if (usuario and usuario.is_authenticated) else None,
    )
    DetalleSolicitud.objects.bulk_create([
        DetalleSolicitud(solicitud=solicitud, producto=prod, cantidad=cantidad)
        for prod, cantidad in lineas
    ])
    return solicitud


# ─────────────────────────────────────────────────────────────────
# TRANSFERENCIAS ENTRE BODEGAS (ENDPOINTS 6 Y 7)
# ─────────────────────────────────────────────────────────────────


@transaction.atomic
def crear_transferencia_bodega(
    *,
    bodega_destino_id=None,
    bodega_destino_codigo=None,
    items=None,
    observacion='',
    referencia_externa='',
    usuario=None,
    estado_inicial='PREPARADA',
):
    """
    Registra una transferencia de productos hacia otra bodega validando stock
    disponible de forma atómica.
    """
    bodega_destino = None
    if bodega_destino_id is not None:
        bodega_destino = BodegaExterna.objects.filter(pk=bodega_destino_id).first()
    elif bodega_destino_codigo:
        bodega_destino = BodegaExterna.objects.filter(
            codigo__iexact=bodega_destino_codigo.strip()
        ).first()
    else:
        raise ValidationDomainError(
            'Debe indicar "bodega_destino_id" o "bodega_destino_codigo".',
            code='missing_bodega_destino',
        )

    if bodega_destino is None:
        raise NotFoundError(
            'La bodega destino especificada no existe.',
            code='bodega_not_found',
        )
    if not bodega_destino.activa:
        raise ConflictError(
            f'La bodega destino "{bodega_destino.nombre}" se encuentra inactiva.',
            code='inactive_bodega',
        )

    ref = (referencia_externa or '').strip()
    if ref and Transferencia.objects.filter(bodega_destino=bodega_destino, referencia_externa=ref).exists():
        raise ConflictError(
            f'Ya existe una transferencia con referencia externa "{ref}" para esta bodega.',
            code='duplicate_reference',
        )

    items_norm = _normalizar_y_validar_items(items)
    lineas = _bloquear_y_validar_productos(items_norm)

    transferencia = Transferencia.objects.create(
        bodega_destino=bodega_destino,
        estado=estado_inicial,
        observacion=(observacion or '').strip(),
        referencia_externa=ref,
        usuario=usuario if (usuario and usuario.is_authenticated) else None,
    )
    DetalleTransferencia.objects.bulk_create([
        DetalleTransferencia(transferencia=transferencia, producto=prod, cantidad=cantidad)
        for prod, cantidad in lineas
    ])
    return transferencia


# ─────────────────────────────────────────────────────────────────
# CONFIRMACIÓN DE RETIRO Y RECEPCIÓN (ENDPOINTS 9 Y 10)
# ─────────────────────────────────────────────────────────────────


def _obtener_orden_bloqueada(tipo_orden, orden_id):
    tipo = (tipo_orden or '').strip().upper()
    if tipo == 'SOLICITUD':
        orden = (
            Solicitud.objects.select_for_update()
            .select_related('sucursal')
            .filter(pk=orden_id)
            .first()
        )
        if orden is None:
            raise NotFoundError(
                f'No existe una solicitud de sucursal con ID {orden_id}.',
                code='solicitud_not_found',
            )
        return tipo, orden
    if tipo == 'TRANSFERENCIA':
        orden = (
            Transferencia.objects.select_for_update()
            .select_related('bodega_destino')
            .filter(pk=orden_id)
            .first()
        )
        if orden is None:
            raise NotFoundError(
                f'No existe una transferencia entre bodegas con ID {orden_id}.',
                code='transferencia_not_found',
            )
        return tipo, orden

    raise ValidationDomainError(
        'El campo "tipo_orden" debe ser "SOLICITUD" o "TRANSFERENCIA".',
        code='invalid_order_type',
    )


def _descontar_stock_orden(*, tipo_orden, orden, usuario=None, motivo_prefix='Despacho'):
    """
    Descuenta el stock físico de los ítems de una orden dentro de una transacción
    y registra los MovimientoStock correspondientes de manera idempotente.
    """
    detalles = list(orden.detalles.select_related('producto').order_by('producto_id'))
    if not detalles:
        raise ConflictError(
            f'La orden {tipo_orden} #{orden.pk} no tiene productos asociados.',
            code='order_without_items',
        )

    producto_ids = [d.producto_id for d in detalles]
    productos_bloqueados = {
        p.id: p
        for p in Producto.objects.select_for_update().filter(id__in=producto_ids).order_by('id')
    }

    errores_stock = []
    for det in detalles:
        prod = productos_bloqueados[det.producto_id]
        if prod.stock < det.cantidad:
            errores_stock.append({
                'sku': prod.sku,
                'nombre': prod.nombre,
                'requerido': det.cantidad,
                'stock_fisico': prod.stock,
            })

    if errores_stock:
        raise ConflictError(
            'No hay stock físico suficiente en bodega para ejecutar el retiro/despacho.',
            code='insufficient_physical_stock',
            errors={'productos': errores_stock},
        )

    destino_nombre = (
        orden.sucursal.nombre if tipo_orden == 'SOLICITUD' else orden.bodega_destino.nombre
    )
    movimientos_creados = []
    for det in detalles:
        prod = productos_bloqueados[det.producto_id]
        filtro_mov = {'tipo': 'EGRESO', 'producto': prod}
        if tipo_orden == 'SOLICITUD':
            filtro_mov['solicitud'] = orden
        else:
            filtro_mov['transferencia'] = orden

        if MovimientoStock.objects.filter(**filtro_mov).exists():
            continue

        mov_kwargs = {
            'producto': prod,
            'tipo': 'EGRESO',
            'cantidad': det.cantidad,
            'motivo': f'{motivo_prefix} {tipo_orden.lower()} #{orden.pk} -> {destino_nombre}',
            'usuario': usuario if (usuario and usuario.is_authenticated) else None,
        }
        if tipo_orden == 'SOLICITUD':
            mov_kwargs['solicitud'] = orden
        else:
            mov_kwargs['transferencia'] = orden

        movimientos_creados.append(MovimientoStock.objects.create(**mov_kwargs))

    return movimientos_creados


@transaction.atomic
def registrar_confirmacion_retiro(
    *,
    tipo_orden,
    orden_id,
    empresa_transporte,
    codigo_despacho='',
    patente_vehiculo='',
    nombre_conductor='',
    rut_conductor='',
    observacion='',
    usuario=None,
):
    """
    Registra la confirmación de retiro por parte de la empresa de transporte,
    descuenta el inventario en Kardex y marca la orden como DESPACHADA.
    """
    tipo, orden = _obtener_orden_bloqueada(tipo_orden, orden_id)

    filtro_retiro = {'solicitud': orden} if tipo == 'SOLICITUD' else {'transferencia': orden}
    if ConfirmacionRetiro.objects.filter(**filtro_retiro).exists() or orden.estado in ('DESPACHADA', 'RECIBIDA'):
        raise ConflictError(
            f'La {tipo.lower()} #{orden.pk} ya registra retiro/despacho previo (estado actual: {orden.estado}).',
            code='already_picked_up',
        )

    if orden.estado not in ESTADOS_LISTOS_RETIRO:
        raise ConflictError(
            f'La {tipo.lower()} #{orden.pk} no está preparada para retiro (estado actual: {orden.estado}).',
            code='order_not_ready_for_pickup',
        )

    movimientos = _descontar_stock_orden(
        tipo_orden=tipo,
        orden=orden,
        usuario=usuario,
        motivo_prefix=f'Retiro transporte ({empresa_transporte})',
    )

    retiro_kwargs = {
        'tipo_orden': tipo,
        'empresa_transporte': empresa_transporte.strip(),
        'codigo_despacho': (codigo_despacho or '').strip(),
        'patente_vehiculo': (patente_vehiculo or '').strip().upper(),
        'nombre_conductor': (nombre_conductor or '').strip(),
        'rut_conductor': (rut_conductor or '').strip(),
        'observacion': (observacion or '').strip(),
    }
    if tipo == 'SOLICITUD':
        retiro_kwargs['solicitud'] = orden
    else:
        retiro_kwargs['transferencia'] = orden

    confirmacion = ConfirmacionRetiro.objects.create(**retiro_kwargs)

    orden.estado = 'DESPACHADA'
    orden.save(update_fields=['estado', 'fecha_actualizacion'])

    return confirmacion, orden, movimientos


@transaction.atomic
def registrar_confirmacion_recepcion(
    *,
    tipo_orden,
    orden_id,
    recibido_por,
    conformidad='COMPLETA',
    observacion='',
):
    """
    Registra la confirmación de recepción por Sucursal u Otra Bodega y marca la
    orden como RECIBIDA.
    """
    tipo, orden = _obtener_orden_bloqueada(tipo_orden, orden_id)

    filtro_recep = {'solicitud': orden} if tipo == 'SOLICITUD' else {'transferencia': orden}
    if ConfirmacionRecepcion.objects.filter(**filtro_recep).exists() or orden.estado == 'RECIBIDA':
        raise ConflictError(
            f'La {tipo.lower()} #{orden.pk} ya registra confirmación de recepción.',
            code='already_received',
        )

    if orden.estado != 'DESPACHADA':
        raise ConflictError(
            f'Solo se puede confirmar recepción de órdenes despachadas (estado actual: {orden.estado}).',
            code='order_not_dispatched',
        )

    recep_kwargs = {
        'tipo_orden': tipo,
        'recibido_por': recibido_por.strip(),
        'conformidad': conformidad,
        'observacion': (observacion or '').strip(),
    }
    if tipo == 'SOLICITUD':
        recep_kwargs['solicitud'] = orden
    else:
        recep_kwargs['transferencia'] = orden

    confirmacion = ConfirmacionRecepcion.objects.create(**recep_kwargs)
    orden.estado = 'RECIBIDA'
    orden.save(update_fields=['estado', 'fecha_actualizacion'])

    return confirmacion, orden


# ─────────────────────────────────────────────────────────────────
# TRANSICIONES SEGURAS PARA LA INTERFAZ WEB
# ─────────────────────────────────────────────────────────────────


@transaction.atomic
def actualizar_estado_solicitud_web(*, solicitud_id, nuevo_estado, observacion=None, usuario=None):
    """
    Actualiza el estado de una solicitud desde el panel web asegurando que
    el egreso de stock solo ocurra una vez y con validación de stock físico.
    """
    solicitud = Solicitud.objects.select_for_update().get(pk=solicitud_id)
    estado_anterior = solicitud.estado

    if observacion is not None:
        solicitud.observacion = observacion

    movimientos = []
    if nuevo_estado == 'DESPACHADA' and estado_anterior != 'DESPACHADA':
        if estado_anterior == 'RECIBIDA':
            raise ConflictError(
                'No se puede volver a DESPACHADA una solicitud ya recibida.',
                code='invalid_transition',
            )
        movimientos = _descontar_stock_orden(
            tipo_orden='SOLICITUD',
            orden=solicitud,
            usuario=usuario,
            motivo_prefix='Despacho web solicitud',
        )

    solicitud.estado = nuevo_estado
    solicitud.save()
    return solicitud, movimientos


# ─────────────────────────────────────────────────────────────────
# SERVICIOS OPERATIVOS PARA API V2
# ─────────────────────────────────────────────────────────────────


@transaction.atomic
def ajustar_stock_producto(*, producto_id, tipo, cantidad, motivo, usuario=None):
    """
    Ejecuta un movimiento de stock (INGRESO, EGRESO o AJUSTE) de forma atómica
    protegiendo el inventario físico y las reservas activas.
    """
    producto = Producto.objects.select_for_update().filter(pk=producto_id).first()
    if producto is None:
        raise NotFoundError(
            f'No existe el producto con ID {producto_id}.',
            code='product_not_found',
        )

    tipo_norm = (tipo or '').strip().upper()
    if tipo_norm not in ('INGRESO', 'EGRESO', 'AJUSTE'):
        raise ValidationDomainError(
            'El tipo de movimiento debe ser INGRESO, EGRESO o AJUSTE.',
            code='invalid_movement_type',
        )

    if tipo_norm in ('INGRESO', 'EGRESO') and cantidad < 1:
        raise ValidationDomainError(
            'Para INGRESO o EGRESO la cantidad debe ser al menos 1.',
            code='invalid_quantity',
        )

    reservado = obtener_stock_reservado_map([producto.id]).get(producto.id, 0)

    if tipo_norm == 'EGRESO':
        disponible = max(0, producto.stock - reservado)
        if cantidad > disponible:
            raise ConflictError(
                f'Stock disponible insuficiente para egresar {cantidad} uds. (disponible: {disponible}, reservado: {reservado}).',
                code='insufficient_stock',
                errors={
                    'sku': producto.sku,
                    'stock_fisico': producto.stock,
                    'stock_reservado': reservado,
                    'stock_disponible': disponible,
                    'solicitado': cantidad,
                },
            )
    elif tipo_norm == 'AJUSTE':
        if cantidad < reservado:
            raise ConflictError(
                f'No se puede ajustar el stock físico a {cantidad} porque hay {reservado} unidades reservadas en órdenes activas.',
                code='stock_below_reserved',
                errors={
                    'sku': producto.sku,
                    'stock_reservado': reservado,
                    'nuevo_stock': cantidad,
                },
            )

    movimiento = MovimientoStock.objects.create(
        producto=producto,
        tipo=tipo_norm,
        cantidad=cantidad,
        motivo=(motivo or '').strip() or f'{tipo_norm} vía API v2',
        usuario=usuario if (usuario and usuario.is_authenticated) else None,
    )
    producto.refresh_from_db()
    return movimiento, producto


@transaction.atomic
def transicionar_estado_orden(*, tipo_orden, orden_id, nuevo_estado, motivo=''):
    """
    Gestiona transiciones de estado previas al despacho (APROBADA, PREPARADA, RECHAZADA)
    validando stock disponible al aprobar/preparar desde PENDIENTE.
    """
    tipo, orden = _obtener_orden_bloqueada(tipo_orden, orden_id)
    estado_actual = orden.estado
    target = (nuevo_estado or '').strip().upper()

    transiciones_validas = {
        'PENDIENTE': {'APROBADA', 'PREPARADA', 'RECHAZADA'},
        'APROBADA': {'PREPARADA', 'RECHAZADA'},
        'PREPARADA': {'RECHAZADA'},
    }

    permitidos = transiciones_validas.get(estado_actual, set())
    if target not in permitidos:
        raise ConflictError(
            f'No es posible pasar una {tipo.lower()} de estado "{estado_actual}" a "{target}".',
            code='invalid_transition',
        )

    # Si estaba PENDIENTE (no reservaba stock) y pasa a APROBADA/PREPARADA, validar stock disponible
    if estado_actual == 'PENDIENTE' and target in ESTADOS_RESERVA_STOCK:
        detalles = list(orden.detalles.select_related('producto').order_by('producto_id'))
        if not detalles:
            raise ConflictError(
                f'La {tipo.lower()} #{orden.pk} no tiene ítems asociados.',
                code='order_without_items',
            )
        productos = {
            p.id: p
            for p in Producto.objects.select_for_update()
            .filter(id__in=[d.producto_id for d in detalles])
            .order_by('id')
        }
        reservado_map = obtener_stock_reservado_map(productos.keys())
        errores = []
        for det in detalles:
            prod = productos[det.producto_id]
            reservado = reservado_map.get(prod.id, 0)
            disponible = max(0, prod.stock - reservado)
            if det.cantidad > disponible:
                errores.append({
                    'sku': prod.sku,
                    'nombre': prod.nombre,
                    'solicitado': det.cantidad,
                    'stock_disponible': disponible,
                })
        if errores:
            raise ConflictError(
                'Stock disponible insuficiente para aprobar/preparar la orden.',
                code='insufficient_stock',
                errors={'productos': errores},
            )

    if motivo and motivo.strip():
        prefijo = f'[{target}] {motivo.strip()}'
        orden.observacion = f'{orden.observacion}\n{prefijo}'.strip() if orden.observacion else prefijo

    orden.estado = target
    orden.save(update_fields=['estado', 'observacion', 'fecha_actualizacion'])
    return orden
