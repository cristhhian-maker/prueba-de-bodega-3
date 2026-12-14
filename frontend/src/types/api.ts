export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiErrorPayload {
  status_code: number;
  code: string;
  detail: string;
  errors?: Record<string, unknown>;
}

export interface CategoriaResumen {
  id: number;
  nombre: string;
  slug: string;
}

export interface MarcaResumen {
  id: number;
  nombre: string;
  pais_origen: string;
}

export interface ProveedorResumen {
  id: number;
  nombre: string;
}

export interface ProductoCatalogo {
  id: number;
  sku: string;
  nombre: string;
  descripcion: string;
  categoria: CategoriaResumen;
  marca: MarcaResumen;
  proveedor: ProveedorResumen | null;
  precio: number;
  stock: number;
  stock_reservado: number;
  stock_disponible: number;
  stock_minimo: number;
  estado_stock: 'Normal' | 'Stock Bajo' | 'Agotado';
  disponible: boolean;
  activo: boolean;
  fecha_actualizacion: string;
}

export interface ProductoStock {
  id: number;
  sku: string;
  nombre: string;
  precio: number;
  stock_fisico: number;
  stock_reservado: number;
  stock_disponible: number;
  stock_minimo: number;
  estado_stock: 'Normal' | 'Stock Bajo' | 'Agotado';
  disponible: boolean;
  activo: boolean;
  fecha_actualizacion: string;
}

export interface InventarioProducto {
  id: number;
  sku: string;
  nombre: string;
  categoria: string;
  marca: string;
  stock_fisico: number;
  stock_reservado: number;
  stock_disponible: number;
  stock_minimo: number;
  estado_stock: 'Normal' | 'Stock Bajo' | 'Agotado';
  disponible: boolean;
  activo: boolean;
  fecha_actualizacion: string;
}

export interface SucursalResumen {
  id: number;
  nombre: string;
  ciudad: string;
  direccion: string;
  encargado: string;
  telefono: string;
}

export interface BodegaExternaResumen {
  id: number;
  codigo: string;
  nombre: string;
  ciudad: string;
  direccion: string;
  encargado: string;
  telefono: string;
}

export type TipoOrden = 'SOLICITUD' | 'TRANSFERENCIA';
export type EstadoOrden =
  | 'PENDIENTE'
  | 'APROBADA'
  | 'PREPARADA'
  | 'DESPACHADA'
  | 'RECIBIDA'
  | 'RECHAZADA';

export interface ItemOrdenDetalle {
  sku: string;
  nombre: string;
  cantidad: number;
  precio_unitario: number;
  subtotal: number;
}

export interface ConfirmacionRetiro {
  id: number;
  tipo_orden: TipoOrden;
  orden_id: number;
  empresa_transporte: string;
  codigo_despacho: string;
  patente_vehiculo: string;
  nombre_conductor: string;
  rut_conductor: string;
  observacion: string;
  fecha_retiro: string;
  estado_orden?: EstadoOrden;
  movimientos_egreso_generados?: number;
}

export interface ConfirmacionRecepcion {
  id: number;
  tipo_orden: TipoOrden;
  orden_id: number;
  recibido_por: string;
  conformidad: 'COMPLETA' | 'PARCIAL';
  conformidad_display: string;
  observacion: string;
  fecha_recepcion: string;
  estado_orden?: EstadoOrden;
}

export interface Solicitud {
  id: number;
  sucursal: SucursalResumen;
  estado: EstadoOrden;
  estado_display: string;
  fecha: string;
  fecha_actualizacion: string;
  observacion: string;
  referencia_externa: string;
  total_unidades: number;
  total_valor: number;
  items: ItemOrdenDetalle[];
  retiro: ConfirmacionRetiro | null;
  recepcion: ConfirmacionRecepcion | null;
}

export interface Transferencia {
  id: number;
  bodega_destino: BodegaExternaResumen;
  estado: EstadoOrden;
  estado_display: string;
  fecha: string;
  fecha_actualizacion: string;
  observacion: string;
  referencia_externa: string;
  total_unidades: number;
  total_valor: number;
  items: ItemOrdenDetalle[];
  retiro: ConfirmacionRetiro | null;
  recepcion: ConfirmacionRecepcion | null;
}

export interface DespachoPendiente {
  codigo_despacho: string;
  tipo_orden: TipoOrden;
  orden_id: number;
  estado: EstadoOrden;
  estado_display: string;
  fecha_solicitud: string;
  destino: {
    tipo: 'SUCURSAL' | 'BODEGA';
    id: number;
    nombre: string;
    codigo?: string;
    direccion: string;
    ciudad: string;
    encargado: string;
    telefono: string;
  };
  total_unidades: number;
  items: { sku: string; nombre: string; cantidad: number }[];
  observacion: string;
}

export interface CrearSolicitudPayload {
  sucursal_id: number;
  observacion?: string;
  referencia_externa?: string;
  items: { sku: string; cantidad: number }[];
}

export interface CrearTransferenciaPayload {
  bodega_destino_id?: number;
  bodega_destino_codigo?: string;
  observacion?: string;
  referencia_externa?: string;
  items: { sku: string; cantidad: number }[];
}

export interface ConfirmarRetiroPayload {
  tipo_orden: TipoOrden;
  orden_id: number;
  empresa_transporte: string;
  codigo_despacho?: string;
  patente_vehiculo?: string;
  nombre_conductor?: string;
  rut_conductor?: string;
  observacion?: string;
}

export interface ConfirmarRecepcionPayload {
  tipo_orden: TipoOrden;
  orden_id: number;
  recibido_por: string;
  conformidad?: 'COMPLETA' | 'PARCIAL';
  observacion?: string;
}
