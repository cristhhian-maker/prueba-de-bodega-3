import { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeftRight,
  Eye,
  Plus,
  RefreshCw,
  Trash2,
  Warehouse,
} from 'lucide-react';
import { bodegaApi } from '../api/client';
import { OrderDetailModal } from '../components/OrderDetailModal';
import { StatusBadge } from '../components/StatusBadge';
import type {
  BodegaExternaResumen,
  InventarioProducto,
  Transferencia,
} from '../types/api';
import { formatApiError, formatCLP, formatFecha } from '../utils/format';

interface TransferCartItem {
  sku: string;
  nombre: string;
  maxDisponible: number;
  cantidad: number;
}

interface Props {
  notify: (type: 'success' | 'error', text: string) => void;
  onConfirmarRecepcionDirecta: (tipo: 'SOLICITUD' | 'TRANSFERENCIA', id: number, onDone: () => void) => void;
}

export function OtraBodegaPortal({ notify, onConfirmarRecepcionDirecta }: Props) {
  const [inventario, setInventario] = useState<InventarioProducto[]>([]);
  const [bodegas, setBodegas] = useState<BodegaExternaResumen[]>([]);
  const [transferencias, setTransferencias] = useState<Transferencia[]>([]);
  const [loading, setLoading] = useState(true);

  // Filtros inventario (Endpoint 5)
  const [q, setQ] = useState('');
  const [soloDisponibles, setSoloDisponibles] = useState(false);

  // Nueva transferencia (Endpoint 6)
  const [bodegaCodigo, setBodegaCodigo] = useState('');
  const [referenciaExterna, setReferenciaExterna] = useState('');
  const [observacion, setObservacion] = useState('');
  const [items, setItems] = useState<TransferCartItem[]>([]);
  const [enviando, setEnviando] = useState(false);

  // Detalle (Endpoint 7)
  const [detalleModal, setDetalleModal] = useState<Transferencia | null>(null);

  const cargarDatos = useCallback(async () => {
    setLoading(true);
    try {
      const [invRes, bodRes, trfRes] = await Promise.all([
        bodegaApi.getInventario({
          q: q || undefined,
          solo_disponibles: soloDisponibles ? true : undefined,
          page_size: 50,
        }),
        bodegaApi.getBodegasExternas(),
        bodegaApi.getTransferencias({ page_size: 20 }),
      ]);
      setInventario(invRes.results);
      setBodegas(bodRes);
      setTransferencias(trfRes.results);
      setBodegaCodigo((prev) => (prev === '' && bodRes.length > 0 ? bodRes[0].codigo : prev));
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, [q, soloDisponibles, notify]);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const agregarItem = (prod: InventarioProducto) => {
    if (prod.stock_disponible <= 0) {
      notify('error', `Sin stock disponible para transferir ${prod.sku}.`);
      return;
    }
    setItems((prev) => {
      const existing = prev.find((x) => x.sku === prod.sku);
      if (existing) {
        return prev.map((x) =>
          x.sku === prod.sku
            ? { ...x, cantidad: Math.min(x.maxDisponible, x.cantidad + 1) }
            : x
        );
      }
      return [
        ...prev,
        {
          sku: prod.sku,
          nombre: prod.nombre,
          maxDisponible: prod.stock_disponible,
          cantidad: 1,
        },
      ];
    });
  };

  const registrarTransferencia = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bodegaCodigo) {
      notify('error', 'Seleccione una bodega destino.');
      return;
    }
    if (items.length === 0) {
      notify('error', 'Agregue al menos un producto a transferir.');
      return;
    }
    setEnviando(true);
    try {
      const creada = await bodegaApi.crearTransferencia({
        bodega_destino_codigo: bodegaCodigo,
        referencia_externa: referenciaExterna,
        observacion,
        items: items.map((i) => ({ sku: i.sku, cantidad: i.cantidad })),
      });
      notify('success', `Transferencia #${creada.id} registrada hacia ${creada.bodega_destino.codigo}.`);
      setItems([]);
      setReferenciaExterna('');
      setObservacion('');
      await cargarDatos();
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setEnviando(false);
    }
  };

  const verDetalle = async (id: number) => {
    try {
      const trf = await bodegaApi.getTransferencia(id);
      setDetalleModal(trf);
    } catch (err) {
      notify('error', formatApiError(err));
    }
  };

  return (
    <div>
      <div className="two-col-grid" style={{ marginBottom: '1.5rem' }}>
        {/* Endpoint 5: Inventario */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Warehouse size={18} color="var(--primary)" />
              <strong>Inventario Disponible en Bodega</strong>
            </div>
            <div className="toolbar">
              <input
                type="text"
                className="input"
                style={{ width: 200 }}
                placeholder="Filtrar SKU o nombre..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem' }}>
                <input
                  type="checkbox"
                  checked={soloDisponibles}
                  onChange={(e) => setSoloDisponibles(e.target.checked)}
                />
                Disponibles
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
                  <th>Físico</th>
                  <th>Reservado</th>
                  <th>Disponible</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan={7} className="empty-state">Cargando inventario...</td></tr>
                ) : inventario.length === 0 ? (
                  <tr><td colSpan={7} className="empty-state">Sin resultados.</td></tr>
                ) : (
                  inventario.map((inv) => (
                    <tr key={inv.id}>
                      <td className="mono">{inv.sku}</td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{inv.nombre}</div>
                        <small style={{ color: 'var(--text-muted)' }}>{inv.categoria} · {inv.marca}</small>
                      </td>
                      <td>{inv.stock_fisico}</td>
                      <td>{inv.stock_reservado}</td>
                      <td><strong>{inv.stock_disponible}</strong></td>
                      <td><StatusBadge value={inv.estado_stock} /></td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={inv.stock_disponible <= 0}
                          onClick={() => agregarItem(inv)}
                        >
                          <Plus size={14} /> Transferir
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Endpoint 6: Solicitar Transferencia */}
        <div className="card">
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <ArrowLeftRight size={18} color="var(--primary)" />
              <strong>Solicitar Transferencia entre Bodegas</strong>
            </div>
            <span className="badge badge-primary">{items.length} ítems</span>
          </div>
          <form className="card-body" onSubmit={registrarTransferencia}>
            <div className="form-group">
              <label className="form-label">Bodega Destino</label>
              <select
                className="select"
                value={bodegaCodigo}
                onChange={(e) => setBodegaCodigo(e.target.value)}
                required
              >
                {bodegas.map((b) => (
                  <option key={b.id} value={b.codigo}>
                    {b.codigo} — {b.nombre}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Referencia Externa (Opcional)</label>
              <input
                type="text"
                className="input"
                placeholder="Ej: BOD-NORTE-2026-14"
                value={referenciaExterna}
                onChange={(e) => setReferenciaExterna(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Observación</label>
              <textarea
                className="textarea"
                rows={2}
                placeholder="Motivo de transferencia..."
                value={observacion}
                onChange={(e) => setObservacion(e.target.value)}
              />
            </div>

            <div style={{ marginBottom: '1rem' }}>
              <div className="form-label">Ítems a transferir</div>
              {items.length === 0 ? (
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
                  Seleccione productos desde el inventario.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  {items.map((item) => (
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
                      <div style={{ flex: 1 }}>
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
                        onChange={(e) =>
                          setItems((prev) =>
                            prev.map((x) =>
                              x.sku === item.sku
                                ? {
                                    ...x,
                                    cantidad: Math.max(
                                      1,
                                      Math.min(x.maxDisponible, Number(e.target.value) || 1)
                                    ),
                                  }
                                : x
                            )
                          )
                        }
                      />
                      <button
                        type="button"
                        className="btn btn-danger-ghost"
                        onClick={() => setItems((p) => p.filter((x) => x.sku !== item.sku))}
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
              disabled={enviando || items.length === 0}
            >
              {enviando ? 'Registrando...' : 'Registrar Transferencia'}
            </button>
          </form>
        </div>
      </div>

      {/* Endpoint 7: Estado de transferencias */}
      <div className="card">
        <div className="card-header">
          <strong>Transferencias entre Bodegas</strong>
          <span className="badge badge-neutral mono">GET /api/v1/transferencias/:id/</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Bodega Destino</th>
                <th>Fecha</th>
                <th>Unidades</th>
                <th>Valorizado</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {transferencias.length === 0 ? (
                <tr><td colSpan={7} className="empty-state">No hay transferencias registradas.</td></tr>
              ) : (
                transferencias.map((trf) => (
                  <tr key={trf.id}>
                    <td className="mono">#{trf.id}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{trf.bodega_destino.nombre}</div>
                      <small className="mono" style={{ color: 'var(--text-muted)' }}>
                        {trf.bodega_destino.codigo} · {trf.bodega_destino.ciudad}
                      </small>
                    </td>
                    <td>{formatFecha(trf.fecha)}</td>
                    <td>{trf.total_unidades} uds.</td>
                    <td>{formatCLP(trf.total_valor)}</td>
                    <td><StatusBadge value={trf.estado} label={trf.estado_display} /></td>
                    <td>
                      <div className="toolbar">
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => void verDetalle(trf.id)}
                        >
                          <Eye size={14} /> Consultar
                        </button>
                        {trf.estado === 'DESPACHADA' && (
                          <button
                            type="button"
                            className="btn btn-success btn-sm"
                            onClick={() =>
                              onConfirmarRecepcionDirecta('TRANSFERENCIA', trf.id, () => void cargarDatos())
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
        orden={detalleModal ? { kind: 'TRANSFERENCIA', data: detalleModal } : null}
        onClose={() => setDetalleModal(null)}
        onConfirmarRecepcion={(tipo, id) => {
          setDetalleModal(null);
          onConfirmarRecepcionDirecta(tipo, id, () => void cargarDatos());
        }}
      />
    </div>
  );
}
