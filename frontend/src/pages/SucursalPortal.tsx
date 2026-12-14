import { useCallback, useEffect, useState } from 'react';
import {
  Eye,
  Plus,
  RefreshCw,
  Search,
  ShoppingCart,
  Store,
  Trash2,
} from 'lucide-react';
import { bodegaApi } from '../api/client';
import { OrderDetailModal } from '../components/OrderDetailModal';
import { StatusBadge } from '../components/StatusBadge';
import type {
  ProductoCatalogo,
  ProductoStock,
  Solicitud,
  SucursalResumen,
} from '../types/api';
import { formatApiError, formatCLP, formatFecha } from '../utils/format';

interface CartItem {
  sku: string;
  nombre: string;
  precio: number;
  maxDisponible: number;
  cantidad: number;
}

interface Props {
  notify: (type: 'success' | 'error', text: string) => void;
  onConfirmarRecepcionDirecta: (tipo: 'SOLICITUD' | 'TRANSFERENCIA', id: number, onDone: () => void) => void;
}

export function SucursalPortal({ notify, onConfirmarRecepcionDirecta }: Props) {
  const [productos, setProductos] = useState<ProductoCatalogo[]>([]);
  const [sucursales, setSucursales] = useState<SucursalResumen[]>([]);
  const [solicitudes, setSolicitudes] = useState<Solicitud[]>([]);
  const [loading, setLoading] = useState(true);

  // Filtros catálogo (Endpoint 1)
  const [busqueda, setBusqueda] = useState('');
  const [soloDisponibles, setSoloDisponibles] = useState(false);

  // Consulta puntual SKU (Endpoint 2)
  const [skuConsulta, setSkuConsulta] = useState('');
  const [stockResultado, setStockResultado] = useState<ProductoStock | null>(null);
  const [consultandoSku, setConsultandoSku] = useState(false);

  // Carrito Solicitud (Endpoint 3)
  const [sucursalId, setSucursalId] = useState<number | ''>('');
  const [observacion, setObservacion] = useState('');
  const [referenciaExterna, setReferenciaExterna] = useState('');
  const [cart, setCart] = useState<CartItem[]>([]);
  const [enviando, setEnviando] = useState(false);

  // Detalle solicitud (Endpoint 4)
  const [detalleModal, setDetalleModal] = useState<Solicitud | null>(null);

  const cargarDatos = useCallback(async () => {
    setLoading(true);
    try {
      const [catRes, sucRes, solRes] = await Promise.all([
        bodegaApi.getProductosCatalogo({
          q: busqueda || undefined,
          disponible: soloDisponibles ? true : undefined,
          page_size: 50,
        }),
        bodegaApi.getSucursales(),
        bodegaApi.getSolicitudes({ page_size: 20 }),
      ]);
      setProductos(catRes.results);
      setSucursales(sucRes);
      setSolicitudes(solRes.results);
      setSucursalId((prev) => (prev === '' && sucRes.length > 0 ? sucRes[0].id : prev));
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, [busqueda, soloDisponibles, notify]);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const consultarStockPorSku = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!skuConsulta.trim()) return;
    setConsultandoSku(true);
    try {
      const res = await bodegaApi.getStockPorSku(skuConsulta);
      setStockResultado(res);
    } catch (err) {
      setStockResultado(null);
      notify('error', formatApiError(err));
    } finally {
      setConsultandoSku(false);
    }
  };

  const agregarAlCarrito = (prod: ProductoCatalogo) => {
    if (prod.stock_disponible <= 0) {
      notify('error', `El producto ${prod.sku} no tiene stock disponible para solicitar.`);
      return;
    }
    setCart((prev) => {
      const existente = prev.find((i) => i.sku === prod.sku);
      if (existente) {
        return prev.map((i) =>
          i.sku === prod.sku
            ? { ...i, cantidad: Math.min(i.maxDisponible, i.cantidad + 1) }
            : i
        );
      }
      return [
        ...prev,
        {
          sku: prod.sku,
          nombre: prod.nombre,
          precio: prod.precio,
          maxDisponible: prod.stock_disponible,
          cantidad: 1,
        },
      ];
    });
  };

  const actualizarCantidad = (sku: string, cantidad: number) => {
    setCart((prev) =>
      prev.map((item) =>
        item.sku === sku
          ? { ...item, cantidad: Math.max(1, Math.min(item.maxDisponible, cantidad || 1)) }
          : item
      )
    );
  };

  const enviarSolicitud = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sucursalId) {
      notify('error', 'Seleccione una sucursal.');
      return;
    }
    if (cart.length === 0) {
      notify('error', 'Agregue al menos un producto al pedido.');
      return;
    }
    setEnviando(true);
    try {
      const creada = await bodegaApi.crearSolicitud({
        sucursal_id: Number(sucursalId),
        observacion,
        referencia_externa: referenciaExterna,
        items: cart.map((c) => ({ sku: c.sku, cantidad: c.cantidad })),
      });
      notify('success', `Solicitud #${creada.id} registrada (${creada.estado_display}).`);
      setCart([]);
      setObservacion('');
      setReferenciaExterna('');
      await cargarDatos();
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setEnviando(false);
    }
  };

  const verDetalleSolicitud = async (id: number) => {
    try {
      const sol = await bodegaApi.getSolicitud(id);
      setDetalleModal(sol);
    } catch (err) {
      notify('error', formatApiError(err));
    }
  };

  return (
    <div>
      {/* Consulta rápida de stock por SKU (Endpoint 2) */}
      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Search size={18} color="var(--primary)" />
            <strong>Consulta Rápida de Stock por SKU</strong>
            <span className="badge badge-neutral mono">GET /api/v1/productos/stock/?sku=...</span>
          </div>
        </div>
        <div className="card-body">
          <form onSubmit={consultarStockPorSku} className="toolbar">
            <input
              type="text"
              className="input"
              style={{ maxWidth: 320 }}
              placeholder="Ej: GTR-FEND-STRAT-01"
              value={skuConsulta}
              onChange={(e) => setSkuConsulta(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={consultandoSku}>
              <Search size={16} /> {consultandoSku ? 'Consultando...' : 'Consultar Stock'}
            </button>
            {stockResultado && (
              <div
                style={{
                  display: 'flex',
                  gap: '1rem',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  padding: '0.5rem 0.9rem',
                  borderRadius: '10px',
                  background: 'var(--surface-subtle)',
                  border: '1px solid var(--border)',
                  fontSize: '0.86rem',
                }}
              >
                <span className="mono"><strong>{stockResultado.sku}</strong></span>
                <span>{stockResultado.nombre}</span>
                <span>Físico: <strong>{stockResultado.stock_fisico}</strong></span>
                <span>Reservado: <strong>{stockResultado.stock_reservado}</strong></span>
                <span>Disponible: <strong>{stockResultado.stock_disponible}</strong></span>
                <StatusBadge value={stockResultado.estado_stock} />
              </div>
            )}
          </form>
        </div>
      </div>

      {/* Catálogo (Endpoint 1) + Carrito Solicitud (Endpoint 3) */}
      <div className="two-col-grid" style={{ marginBottom: '1.5rem' }}>
        <div className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Store size={18} color="var(--primary)" />
              <strong>Catálogo Disponible para Abastecimiento</strong>
            </div>
            <div className="toolbar">
              <input
                type="text"
                className="input"
                style={{ width: 210 }}
                placeholder="Buscar nombre o SKU..."
                value={busqueda}
                onChange={(e) => setBusqueda(e.target.value)}
              />
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={soloDisponibles}
                  onChange={(e) => setSoloDisponibles(e.target.checked)}
                />
                Solo con stock
              </label>
              <button type="button" className="btn btn-outline btn-sm" onClick={() => void cargarDatos()}>
                <RefreshCw size={14} />
              </button>
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Producto</th>
                  <th>Precio</th>
                  <th>Disp. / Físico</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan={6} className="empty-state">Cargando catálogo...</td></tr>
                ) : productos.length === 0 ? (
                  <tr><td colSpan={6} className="empty-state">Sin productos coincidentes.</td></tr>
                ) : (
                  productos.map((p) => (
                    <tr key={p.id}>
                      <td className="mono">{p.sku}</td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{p.nombre}</div>
                        <small style={{ color: 'var(--text-muted)' }}>
                          {p.categoria.nombre} · {p.marca.nombre}
                        </small>
                      </td>
                      <td>{formatCLP(p.precio)}</td>
                      <td>
                        <strong>{p.stock_disponible}</strong>{' '}
                        <small style={{ color: 'var(--text-muted)' }}>/ {p.stock}</small>
                      </td>
                      <td><StatusBadge value={p.estado_stock} /></td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={p.stock_disponible <= 0}
                          onClick={() => agregarAlCarrito(p)}
                        >
                          <Plus size={14} /> Agregar
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Formulario Solicitud de Reposición */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <ShoppingCart size={18} color="var(--primary)" />
              <strong>Nueva Solicitud de Sucursal</strong>
            </div>
            <span className="badge badge-primary">{cart.length} ítems</span>
          </div>
          <form className="card-body" onSubmit={enviarSolicitud}>
            <div className="form-group">
              <label className="form-label">Sucursal Solicitante</label>
              <select
                className="select"
                value={sucursalId}
                onChange={(e) => setSucursalId(Number(e.target.value))}
                required
              >
                {sucursales.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.nombre} ({s.ciudad})
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Referencia Externa (Opcional)</label>
              <input
                type="text"
                className="input"
                placeholder="Ej: SUC-STGO-2026-09"
                value={referenciaExterna}
                onChange={(e) => setReferenciaExterna(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Observación</label>
              <textarea
                className="textarea"
                rows={2}
                placeholder="Notas de reposición..."
                value={observacion}
                onChange={(e) => setObservacion(e.target.value)}
              />
            </div>

            <div style={{ marginBottom: '1rem' }}>
              <div className="form-label">Productos en la solicitud</div>
              {cart.length === 0 ? (
                <div
                  style={{
                    padding: '1rem',
                    borderRadius: '10px',
                    border: '1px dashed #cbd5e1',
                    textAlign: 'center',
                    fontSize: '0.84rem',
                    color: 'var(--text-muted)',
                  }}
                >
                  Agregue productos desde el catálogo de la izquierda.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  {cart.map((item) => (
                    <div
                      key={item.sku}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '0.5rem',
                        padding: '0.55rem 0.7rem',
                        border: '1px solid var(--border)',
                        borderRadius: '10px',
                      }}
                    >
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div style={{ fontSize: '0.84rem', fontWeight: 600 }}>{item.nombre}</div>
                        <small className="mono" style={{ color: 'var(--text-muted)' }}>
                          {item.sku} · Máx {item.maxDisponible}
                        </small>
                      </div>
                      <input
                        type="number"
                        className="input"
                        style={{ width: 72 }}
                        min={1}
                        max={item.maxDisponible}
                        value={item.cantidad}
                        onChange={(e) => actualizarCantidad(item.sku, Number(e.target.value))}
                      />
                      <button
                        type="button"
                        className="btn btn-danger-ghost"
                        onClick={() => setCart((p) => p.filter((x) => x.sku !== item.sku))}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: '100%' }}
              disabled={enviando || cart.length === 0}
            >
              {enviando ? 'Registrando solicitud...' : 'Enviar Solicitud a Bodega'}
            </button>
          </form>
        </div>
      </div>

      {/* Listado y estado de solicitudes (Endpoint 4) */}
      <div className="card">
        <div className="card-header">
          <strong>Estado de Solicitudes de Reposición</strong>
          <span className="badge badge-neutral mono">GET /api/v1/solicitudes-productos/:id/</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Sucursal</th>
                <th>Fecha</th>
                <th>Unidades</th>
                <th>Total</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {solicitudes.length === 0 ? (
                <tr><td colSpan={7} className="empty-state">No hay solicitudes registradas.</td></tr>
              ) : (
                solicitudes.map((sol) => (
                  <tr key={sol.id}>
                    <td className="mono">#{sol.id}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{sol.sucursal.nombre}</div>
                      <small style={{ color: 'var(--text-muted)' }}>{sol.sucursal.ciudad}</small>
                    </td>
                    <td>{formatFecha(sol.fecha)}</td>
                    <td>{sol.total_unidades} uds.</td>
                    <td>{formatCLP(sol.total_valor)}</td>
                    <td><StatusBadge value={sol.estado} label={sol.estado_display} /></td>
                    <td>
                      <div className="toolbar">
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => void verDetalleSolicitud(sol.id)}
                        >
                          <Eye size={14} /> Consultar
                        </button>
                        {sol.estado === 'DESPACHADA' && (
                          <button
                            type="button"
                            className="btn btn-success btn-sm"
                            onClick={() =>
                              onConfirmarRecepcionDirecta('SOLICITUD', sol.id, () => void cargarDatos())
                            }
                          >
                            Confirmar Recepción
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <OrderDetailModal
        orden={detalleModal ? { kind: 'SOLICITUD', data: detalleModal } : null}
        onClose={() => setDetalleModal(null)}
        onConfirmarRecepcion={(tipo, id) => {
          setDetalleModal(null);
          onConfirmarRecepcionDirecta(tipo, id, () => void cargarDatos());
        }}
      />
    </div>
  );
}
