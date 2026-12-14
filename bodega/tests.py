from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from bodega.models import (
    BodegaExterna,
    Categoria,
    ConfirmacionRecepcion,
    ConfirmacionRetiro,
    DetalleSolicitud,
    Marca,
    MovimientoStock,
    Producto,
    Proveedor,
    Solicitud,
    Sucursal,
    Transferencia,
)


class BodegaApiV1Tests(APITestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(
            nombre='Instrumentos de Cuerda',
            slug='instrumentos-de-cuerda',
            descripcion='Guitarras y bajos',
        )
        self.marca = Marca.objects.create(nombre='Fender', pais_origen='EE.UU.')
        self.proveedor = Proveedor.objects.create(nombre='Importadora Andina', rut='76.111.222-3')

        self.prod_disponible = Producto.objects.create(
            sku='GTR-FEND-001',
            nombre='Fender Stratocaster Player',
            descripcion='Guitarra eléctrica',
            categoria=self.categoria,
            marca=self.marca,
            proveedor=self.proveedor,
            precio=899000,
            stock=10,
            stock_minimo=3,
            activo=True,
        )
        self.prod_agotado = Producto.objects.create(
            sku='AMP-MARS-000',
            nombre='Marshall Valvular Agotado',
            categoria=self.categoria,
            marca=self.marca,
            precio=500000,
            stock=0,
            stock_minimo=2,
            activo=True,
        )
        self.prod_inactivo = Producto.objects.create(
            sku='OLD-DISC-999',
            nombre='Producto Descontinuado',
            categoria=self.categoria,
            marca=self.marca,
            precio=10000,
            stock=5,
            stock_minimo=1,
            activo=False,
        )

        self.sucursal = Sucursal.objects.create(
            nombre='Sucursal Providencia',
            direccion='Av. Providencia 2155',
            ciudad='Santiago',
            encargado='Daniela Morales',
            telefono='+56 2 2234 5566',
            activa=True,
        )
        self.sucursal_inactiva = Sucursal.objects.create(
            nombre='Sucursal Cerrada',
            ciudad='Valdivia',
            activa=False,
        )

        self.bodega_norte = BodegaExterna.objects.create(
            codigo='BOD-NORTE',
            nombre='Bodega Regional Norte',
            direccion='Av. Industrial 500',
            ciudad='Antofagasta',
            encargado='Rodrigo Fuentes',
            telefono='+56 55 245 8800',
            activa=True,
        )
        self.bodega_inactiva = BodegaExterna.objects.create(
            codigo='BOD-OFF',
            nombre='Bodega Inactiva',
            activa=False,
        )

    # ── Endpoint 1: GET /api/v1/productos/ ────────────────────────
    def test_catalogo_productos_solo_activos_y_filtros(self):
        resp = self.client.get('/api/v1/productos/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        skus = [item['sku'] for item in resp.data['results']]
        self.assertIn('GTR-FEND-001', skus)
        self.assertIn('AMP-MARS-000', skus)
        self.assertNotIn('OLD-DISC-999', skus)

        resp_disp = self.client.get('/api/v1/productos/?disponible=true')
        self.assertEqual(resp_disp.status_code, status.HTTP_200_OK)
        self.assertEqual([i['sku'] for i in resp_disp.data['results']], ['GTR-FEND-001'])

    # ── Endpoint 2: GET /api/v1/productos/stock/ ──────────────────
    def test_consulta_stock_por_sku(self):
        resp_missing = self.client.get('/api/v1/productos/stock/')
        self.assertEqual(resp_missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp_missing.data['code'], 'missing_sku')

        resp_not_found = self.client.get('/api/v1/productos/stock/?sku=NO-EXISTE')
        self.assertEqual(resp_not_found.status_code, status.HTTP_404_NOT_FOUND)

        resp_ok = self.client.get('/api/v1/productos/stock/?sku=gtr-fend-001')
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ok.data['sku'], 'GTR-FEND-001')
        self.assertEqual(resp_ok.data['stock_fisico'], 10)
        self.assertEqual(resp_ok.data['stock_reservado'], 0)
        self.assertEqual(resp_ok.data['stock_disponible'], 10)
        self.assertTrue(resp_ok.data['disponible'])

    # ── Endpoint 3 y 4: Solicitudes de Sucursal ───────────────────
    def test_crear_y_consultar_solicitud_sucursal_y_reserva_stock(self):
        payload = {
            'sucursal_id': self.sucursal.id,
            'observacion': 'Reposición urgente',
            'referencia_externa': 'SUC-REQ-01',
            'items': [{'sku': 'GTR-FEND-001', 'cantidad': 4}],
        }
        resp = self.client.post('/api/v1/solicitudes-productos/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        sol_id = resp.data['id']
        self.assertEqual(resp.data['estado'], 'PREPARADA')
        self.assertEqual(resp.data['total_unidades'], 4)

        # El stock disponible debe descontar las 4 unidades reservadas
        resp_stock = self.client.get('/api/v1/productos/stock/?sku=GTR-FEND-001')
        self.assertEqual(resp_stock.data['stock_fisico'], 10)
        self.assertEqual(resp_stock.data['stock_reservado'], 4)
        self.assertEqual(resp_stock.data['stock_disponible'], 6)

        # Consultar detalle por ID (Endpoint 4)
        resp_det = self.client.get(f'/api/v1/solicitudes-productos/{sol_id}/')
        self.assertEqual(resp_det.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_det.data['id'], sol_id)
        self.assertEqual(resp_det.data['items'][0]['sku'], 'GTR-FEND-001')

        # No debe permitir sobrepasar stock disponible (quedan 6)
        resp_exceso = self.client.post(
            '/api/v1/solicitudes-productos/',
            {
                'sucursal_id': self.sucursal.id,
                'items': [{'sku': 'GTR-FEND-001', 'cantidad': 7}],
            },
            format='json',
        )
        self.assertEqual(resp_exceso.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(resp_exceso.data['code'], 'insufficient_stock')

    def test_solicitud_validaciones_negativas(self):
        # Sucursal inactiva
        resp = self.client.post(
            '/api/v1/solicitudes-productos/',
            {'sucursal_id': self.sucursal_inactiva.id, 'items': [{'sku': 'GTR-FEND-001', 'cantidad': 1}]},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

        # Producto inactivo
        resp_inact = self.client.post(
            '/api/v1/solicitudes-productos/',
            {'sucursal_id': self.sucursal.id, 'items': [{'sku': 'OLD-DISC-999', 'cantidad': 1}]},
            format='json',
        )
        self.assertEqual(resp_inact.status_code, status.HTTP_409_CONFLICT)

        # SKU duplicado
        resp_dup = self.client.post(
            '/api/v1/solicitudes-productos/',
            {
                'sucursal_id': self.sucursal.id,
                'items': [
                    {'sku': 'GTR-FEND-001', 'cantidad': 1},
                    {'sku': 'GTR-FEND-001', 'cantidad': 2},
                ],
            },
            format='json',
        )
        self.assertEqual(resp_dup.status_code, status.HTTP_400_BAD_REQUEST)

    # ── Endpoint 5, 6 y 7: Inventario y Transferencias (Otra Bodega) ─
    def test_inventario_y_transferencia_entre_bodegas(self):
        resp_inv = self.client.get('/api/v1/inventario/?solo_disponibles=true')
        self.assertEqual(resp_inv.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_inv.data['results']), 1)

        # Registrar transferencia usando código de bodega
        resp_trf = self.client.post(
            '/api/v1/transferencias/',
            {
                'bodega_destino_codigo': 'BOD-NORTE',
                'observacion': 'Transferencia por quiebre de stock',
                'referencia_externa': 'TRF-EXT-100',
                'items': [{'sku': 'GTR-FEND-001', 'cantidad': 3}],
            },
            format='json',
        )
        self.assertEqual(resp_trf.status_code, status.HTTP_201_CREATED)
        trf_id = resp_trf.data['id']
        self.assertEqual(resp_trf.data['estado'], 'PREPARADA')
        self.assertEqual(resp_trf.data['bodega_destino']['codigo'], 'BOD-NORTE')

        # Consultar estado de transferencia (Endpoint 7)
        resp_get = self.client.get(f'/api/v1/transferencias/{trf_id}/')
        self.assertEqual(resp_get.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_get.data['total_unidades'], 3)

    # ── Endpoints 8, 9 y 10: Despachos, Retiro y Recepción ────────
    def test_flujo_completo_solicitud_y_transferencia_retiro_recepcion(self):
        # Crear 1 solicitud (3 uds) y 1 transferencia (2 uds)
        sol_resp = self.client.post(
            '/api/v1/solicitudes-productos/',
            {
                'sucursal_id': self.sucursal.id,
                'items': [{'sku': 'GTR-FEND-001', 'cantidad': 3}],
            },
            format='json',
        )
        sol_id = sol_resp.data['id']

        trf_resp = self.client.post(
            '/api/v1/transferencias/',
            {
                'bodega_destino_id': self.bodega_norte.id,
                'items': [{'sku': 'GTR-FEND-001', 'cantidad': 2}],
            },
            format='json',
        )
        trf_id = trf_resp.data['id']

        # Crear también una solicitud PENDIENTE (no debe aparecer en despachos pendientes)
        sol_pendiente = Solicitud.objects.create(sucursal=self.sucursal, estado='PENDIENTE')
        DetalleSolicitud.objects.create(solicitud=sol_pendiente, producto=self.prod_disponible, cantidad=1)

        # Endpoint 8: Transporte consulta despachos pendientes
        resp_desp = self.client.get('/api/v1/despachos-pendientes/')
        self.assertEqual(resp_desp.status_code, status.HTTP_200_OK)
        codigos = [d['codigo_despacho'] for d in resp_desp.data['results']]
        self.assertIn(f'SOL-{sol_id}', codigos)
        self.assertIn(f'TRF-{trf_id}', codigos)
        self.assertNotIn(f'SOL-{sol_pendiente.pk}', codigos)

        # No se puede confirmar recepción antes del retiro
        resp_recep_antes = self.client.post(
            '/api/v1/confirmaciones-recepcion/',
            {
                'tipo_orden': 'SOLICITUD',
                'orden_id': sol_id,
                'recibido_por': 'Daniela Morales',
            },
            format='json',
        )
        self.assertEqual(resp_recep_antes.status_code, status.HTTP_409_CONFLICT)

        # Endpoint 9: Transporte confirma retiro de la solicitud
        resp_retiro_sol = self.client.post(
            '/api/v1/confirmaciones-retiro/',
            {
                'tipo_orden': 'SOLICITUD',
                'orden_id': sol_id,
                'empresa_transporte': 'Chilexpress Cargo',
                'codigo_despacho': 'GUIA-001',
                'patente_vehiculo': 'ab1234',
                'nombre_conductor': 'Carlos Soto',
            },
            format='json',
        )
        self.assertEqual(resp_retiro_sol.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_retiro_sol.data['estado_orden'], 'DESPACHADA')
        self.assertEqual(resp_retiro_sol.data['patente_vehiculo'], 'AB1234')

        # Stock físico baja de 10 a 7, reservado baja de 5 a 2, disponible sigue siendo 5
        self.prod_disponible.refresh_from_db()
        self.assertEqual(self.prod_disponible.stock, 7)
        self.assertEqual(self.prod_disponible.stock_reservado, 2)
        self.assertEqual(self.prod_disponible.stock_disponible, 5)
        self.assertEqual(MovimientoStock.objects.filter(solicitud_id=sol_id, tipo='EGRESO').count(), 1)

        # Doble retiro debe ser rechazado (idempotencia / estado)
        resp_retiro_dup = self.client.post(
            '/api/v1/confirmaciones-retiro/',
            {
                'tipo_orden': 'SOLICITUD',
                'orden_id': sol_id,
                'empresa_transporte': 'Chilexpress Cargo',
            },
            format='json',
        )
        self.assertEqual(resp_retiro_dup.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(resp_retiro_dup.data['code'], 'already_picked_up')

        # Retirar también la transferencia
        resp_retiro_trf = self.client.post(
            '/api/v1/confirmaciones-retiro/',
            {
                'tipo_orden': 'TRANSFERENCIA',
                'orden_id': trf_id,
                'empresa_transporte': 'Starken Logística',
            },
            format='json',
        )
        self.assertEqual(resp_retiro_trf.status_code, status.HTTP_201_CREATED)
        self.prod_disponible.refresh_from_db()
        self.assertEqual(self.prod_disponible.stock, 5)
        self.assertEqual(self.prod_disponible.stock_reservado, 0)

        # Ya no quedan despachos pendientes
        resp_desp_vacio = self.client.get('/api/v1/despachos-pendientes/')
        self.assertEqual(resp_desp_vacio.data['count'], 0)

        # Endpoint 10: Sucursal y Otra Bodega confirman recepción
        resp_recep_sol = self.client.post(
            '/api/v1/confirmaciones-recepcion/',
            {
                'tipo_orden': 'SOLICITUD',
                'orden_id': sol_id,
                'recibido_por': 'Daniela Morales',
                'conformidad': 'COMPLETA',
                'observacion': 'Todo en orden',
            },
            format='json',
        )
        self.assertEqual(resp_recep_sol.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_recep_sol.data['estado_orden'], 'RECIBIDA')

        resp_recep_trf = self.client.post(
            '/api/v1/confirmaciones-recepcion/',
            {
                'tipo_orden': 'TRANSFERENCIA',
                'orden_id': trf_id,
                'recibido_por': 'Rodrigo Fuentes',
            },
            format='json',
        )
        self.assertEqual(resp_recep_trf.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_recep_trf.data['estado_orden'], 'RECIBIDA')

        # Doble recepción rechazada
        resp_recep_dup = self.client.post(
            '/api/v1/confirmaciones-recepcion/',
            {
                'tipo_orden': 'SOLICITUD',
                'orden_id': sol_id,
                'recibido_por': 'Daniela Morales',
            },
            format='json',
        )
        self.assertEqual(resp_recep_dup.status_code, status.HTTP_409_CONFLICT)

        # Consultar estado final de solicitud y transferencia incluye retiro y recepción
        sol_final = self.client.get(f'/api/v1/solicitudes-productos/{sol_id}/')
        self.assertEqual(sol_final.data['estado'], 'RECIBIDA')
        self.assertIsNotNone(sol_final.data['retiro'])
        self.assertIsNotNone(sol_final.data['recepcion'])

        trf_final = self.client.get(f'/api/v1/transferencias/{trf_id}/')
        self.assertEqual(trf_final.data['estado'], 'RECIBIDA')
        self.assertIsNotNone(trf_final.data['retiro'])
        self.assertIsNotNone(trf_final.data['recepcion'])

    # ── Descubrimiento, Documentación y Vistas Web ────────────────
    def test_api_root_y_openapi_docs(self):
        self.assertEqual(self.client.get('/api/v1/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/v1/schema/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/v1/docs/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, status.HTTP_200_OK)

        resp_suc = self.client.get('/api/v1/sucursales/')
        self.assertEqual(resp_suc.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_suc.data), 1)

        resp_bod = self.client.get('/api/v1/bodegas-externas/')
        self.assertEqual(resp_bod.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_bod.data), 1)


class DrfRouterViewSetsTests(APITestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(
            nombre='Amplificación',
            slug='amplificacion',
            descripcion='Amplificadores de guitarra y bajo',
        )
        self.marca = Marca.objects.create(nombre='Marshall', pais_origen='Reino Unido')
        self.proveedor = Proveedor.objects.create(nombre='ProAudio Chile', rut='76.222.333-4')
        self.sucursal = Sucursal.objects.create(
            nombre='Sucursal Maipú',
            ciudad='Santiago',
            activa=True,
        )
        self.producto = Producto.objects.create(
            sku='AMP-MARS-DSL40',
            nombre='Marshall DSL40CR',
            categoria=self.categoria,
            marca=self.marca,
            proveedor=None,
            precio=849000,
            stock=12,
            stock_minimo=4,
            activo=True,
        )

    def test_router_api_root_y_listados_basicos(self):
        resp_root = self.client.get('/api/')
        self.assertEqual(resp_root.status_code, status.HTTP_200_OK)
        for endpoint in (
            '/api/categorias/',
            '/api/marcas/',
            '/api/proveedores/',
            '/api/productos/',
            '/api/sucursales/',
            '/api/solicitudes/',
            '/api/detalles-solicitud/',
        ):
            res = self.client.get(endpoint)
            self.assertEqual(res.status_code, status.HTTP_200_OK, endpoint)

    def test_crud_producto_con_campos_calculados_y_relaciones(self):
        payload = {
            'sku': 'AMP-MARS-MG15',
            'nombre': 'Marshall MG15G',
            'descripcion': 'Combo 15W práctica',
            'categoria': self.categoria.id,
            'marca': self.marca.id,
            'proveedor': self.proveedor.id,
            'precio': 139000,
            'stock': 15,
            'stock_minimo': 5,
            'activo': True,
        }
        resp_post = self.client.post('/api/productos/', payload, format='json')
        self.assertEqual(resp_post.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_post.data['categoria_nombre'], 'Amplificación')
        self.assertEqual(resp_post.data['marca_nombre'], 'Marshall')
        self.assertEqual(resp_post.data['proveedor_nombre'], 'ProAudio Chile')
        self.assertEqual(resp_post.data['stock_reservado'], 0)
        self.assertEqual(resp_post.data['stock_disponible'], 15)
        self.assertEqual(resp_post.data['estado_stock'], 'Normal')

        # Producto sin proveedor debe devolver proveedor_nombre = None sin fallar
        resp_get = self.client.get(f'/api/productos/{self.producto.id}/')
        self.assertEqual(resp_get.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp_get.data['proveedor_nombre'])

    def test_crear_solicitud_anidada_con_detalles_atomicamente(self):
        payload = {
            'sucursal': self.sucursal.id,
            'estado': 'APROBADA',
            'observacion': 'Reposición mensual',
            'detalles': [
                {'producto': self.producto.id, 'cantidad': 3},
            ],
        }
        resp = self.client.post('/api/solicitudes/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['sucursal_nombre'], 'Sucursal Maipú')
        self.assertEqual(resp.data['total_productos'], 3)
        self.assertEqual(len(resp.data['detalles']), 1)
        self.assertEqual(resp.data['detalles'][0]['producto_sku'], 'AMP-MARS-DSL40')
        self.assertEqual(int(resp.data['detalles'][0]['subtotal']), 849000 * 3)

        # La reserva en APROBADA debe reflejarse en ProductoSerializer
        resp_prod = self.client.get(f'/api/productos/{self.producto.id}/')
        self.assertEqual(resp_prod.data['stock_reservado'], 3)
        self.assertEqual(resp_prod.data['stock_disponible'], 9)

        # Lista vacía o duplicada debe rechazarse
        resp_vacio = self.client.post(
            '/api/solicitudes/',
            {'sucursal': self.sucursal.id, 'detalles': []},
            format='json',
        )
        self.assertEqual(resp_vacio.status_code, status.HTTP_400_BAD_REQUEST)

