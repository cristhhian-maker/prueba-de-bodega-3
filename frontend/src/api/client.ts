import type {
  ApiErrorPayload,
  BodegaExternaResumen,
  ConfirmacionRecepcion,
  ConfirmacionRetiro,
  ConfirmarRecepcionPayload,
  ConfirmarRetiroPayload,
  CrearSolicitudPayload,
  CrearTransferenciaPayload,
  DespachoPendiente,
  InventarioProducto,
  PaginatedResponse,
  ProductoCatalogo,
  ProductoStock,
  Solicitud,
  SucursalResumen,
  Transferencia,
} from '../types/api';

const API_BASE = '/api/v1';

export class ApiClientError extends Error {
  status: number;
  code: string;
  errors?: Record<string, unknown>;

  constructor(payload: ApiErrorPayload) {
    super(payload.detail || 'Error al comunicarse con Bodega.');
    this.name = 'ApiClientError';
    this.status = payload.status_code;
    this.code = payload.code;
    this.errors = payload.errors;
  }
}

function buildQuery(params?: Record<string, string | number | boolean | undefined>): string {
  if (!params) return '';
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      search.set(key, String(value));
    }
  });
  const qs = search.toString();
  return qs ? `?${qs}` : '';
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  const text = await response.text();
  const data = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const errPayload: ApiErrorPayload =
      data && typeof data === 'object' && 'detail' in data
        ? data
        : {
            status_code: response.status,
            code: 'http_error',
            detail: `Error HTTP ${response.status}`,
          };
    throw new ApiClientError(errPayload);
  }

  return data as T;
}

export const bodegaApi = {
  // 1. Catálogo de productos (Sucursal)
  getProductosCatalogo(params?: {
    q?: string;
    categoria?: string;
    disponible?: boolean;
    page?: number;
    page_size?: number;
  }) {
    return request<PaginatedResponse<ProductoCatalogo>>(`/productos/${buildQuery(params)}`);
  },

  // 2. Consulta stock por SKU (Sucursal)
  getStockPorSku(sku: string) {
    return request<ProductoStock>(`/productos/stock/${buildQuery({ sku: sku.trim() })}`);
  },

  // 3. Registrar solicitud de productos (Sucursal)
  crearSolicitud(payload: CrearSolicitudPayload) {
    return request<Solicitud>('/solicitudes-productos/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // 4. Listar y consultar detalle/estado de solicitud (Sucursal)
  getSolicitudes(params?: { estado?: string; sucursal_id?: number; page_size?: number }) {
    return request<PaginatedResponse<Solicitud>>(`/solicitudes-productos/${buildQuery(params)}`);
  },

  getSolicitud(id: number) {
    return request<Solicitud>(`/solicitudes-productos/${id}/`);
  },

  // 5. Inventario para Otra Bodega
  getInventario(params?: {
    q?: string;
    sku?: string;
    solo_disponibles?: boolean;
    page_size?: number;
  }) {
    return request<PaginatedResponse<InventarioProducto>>(`/inventario/${buildQuery(params)}`);
  },

  // 6 y 7. Transferencias entre bodegas (Otra Bodega)
  getTransferencias(params?: { estado?: string; bodega_codigo?: string; page_size?: number }) {
    return request<PaginatedResponse<Transferencia>>(`/transferencias/${buildQuery(params)}`);
  },

  getTransferencia(id: number) {
    return request<Transferencia>(`/transferencias/${id}/`);
  },

  crearTransferencia(payload: CrearTransferenciaPayload) {
    return request<Transferencia>('/transferencias/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // 8. Despachos pendientes (Transporte)
  getDespachosPendientes(params?: { tipo?: string; destino?: string; page_size?: number }) {
    return request<PaginatedResponse<DespachoPendiente>>(
      `/despachos-pendientes/${buildQuery(params)}`
    );
  },

  // 9. Confirmaciones de retiro (Transporte)
  getConfirmacionesRetiro(params?: { page_size?: number }) {
    return request<PaginatedResponse<ConfirmacionRetiro>>(
      `/confirmaciones-retiro/${buildQuery(params)}`
    );
  },

  confirmarRetiro(payload: ConfirmarRetiroPayload) {
    return request<ConfirmacionRetiro>('/confirmaciones-retiro/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // 10. Confirmaciones de recepción (Sucursal / Otra Bodega)
  getConfirmacionesRecepcion(params?: { page_size?: number }) {
    return request<PaginatedResponse<ConfirmacionRecepcion>>(
      `/confirmaciones-recepcion/${buildQuery(params)}`
    );
  },

  confirmarRecepcion(payload: ConfirmarRecepcionPayload) {
    return request<ConfirmacionRecepcion>('/confirmaciones-recepcion/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // Catálogos auxiliares
  getSucursales() {
    return request<SucursalResumen[]>('/sucursales/');
  },

  getBodegasExternas() {
    return request<BodegaExternaResumen[]>('/bodegas-externas/');
  },
};
