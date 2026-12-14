import { CheckCircle2, PackageCheck, Truck, X } from 'lucide-react';
import type { Solicitud, Transferencia } from '../types/api';
import { formatCLP, formatFecha } from '../utils/format';
import { StatusBadge } from './StatusBadge';

type Orden =
  | { kind: 'SOLICITUD'; data: Solicitud }
  | { kind: 'TRANSFERENCIA'; data: Transferencia };

interface Props {
  orden: Orden | null;
  onClose: () => void;
  onConfirmarRecepcion?: (tipo: 'SOLICITUD' | 'TRANSFERENCIA', id: number) => void;
}

export function OrderDetailModal({ orden, onClose, onConfirmarRecepcion }: Props) {
  if (!orden) return null;

  const isSolicitud = orden.kind === 'SOLICITUD';
  const d = orden.data;
  const destinoNombre = isSolicitud
    ? (d as Solicitud).sucursal.nombre
    : (d as Transferencia).bodega_destino.nombre;
  const destinoCiudad = isSolicitud
    ? (d as Solicitud).sucursal.ciudad
    : (d as Transferencia).bodega_destino.ciudad;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="card-header">
          <div>
            <h3 style={{ margin: 0 }}>
              {isSolicitud ? `Solicitud Sucursal #${d.id}` : `Transferencia Bodega #${d.id}`}
            </h3>
            <small style={{ color: 'var(--text-muted)' }}>
              Destino: <strong>{destinoNombre}</strong> {destinoCiudad ? `(${destinoCiudad})` : ''}
            </small>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <StatusBadge value={d.estado} label={d.estado_display} />
            <button type="button" className="btn btn-outline btn-sm" onClick={onClose}>
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="card-body">
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
              gap: '0.75rem',
              marginBottom: '1.1rem',
              padding: '0.85rem',
              background: 'var(--surface-subtle)',
              borderRadius: '12px',
            }}
          >
            <div>
              <div className="kpi-label">Fecha Solicitud</div>
              <strong>{formatFecha(d.fecha)}</strong>
            </div>
            <div>
              <div className="kpi-label">Total Unidades</div>
              <strong>{d.total_unidades} uds.</strong>
            </div>
            <div>
              <div className="kpi-label">Valorizado</div>
              <strong>{formatCLP(d.total_valor)}</strong>
            </div>
            <div>
              <div className="kpi-label">Referencia Externa</div>
              <span className="mono">{d.referencia_externa || '-'}</span>
            </div>
          </div>

          {d.observacion && (
            <p style={{ margin: '0 0 1rem', fontSize: '0.88rem', color: 'var(--text-muted)' }}>
              <strong>Observación:</strong> {d.observacion}
            </p>
          )}

          <h4 style={{ margin: '0 0 0.6rem' }}>Detalle de Productos</h4>
          <div className="table-wrap" style={{ border: '1px solid var(--border)', borderRadius: '12px' }}>
            <table>
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Producto</th>
                  <th>Precio Unit.</th>
                  <th>Cantidad</th>
                  <th>Subtotal</th>
                </tr>
              </thead>
              <tbody>
                {d.items.map((item) => (
                  <tr key={item.sku}>
                    <td className="mono">{item.sku}</td>
                    <td>{item.nombre}</td>
                    <td>{formatCLP(item.precio_unitario)}</td>
                    <td>
                      <strong>{item.cantidad}</strong>
                    </td>
                    <td>{formatCLP(item.subtotal)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))',
              gap: '0.9rem',
              marginTop: '1.15rem',
            }}
          >
            <div
              style={{
                border: '1px solid var(--border)',
                borderRadius: '12px',
                padding: '0.9rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.5rem' }}>
                <Truck size={16} />
                <strong>Confirmación de Retiro (Transporte)</strong>
              </div>
              {d.retiro ? (
                <div style={{ fontSize: '0.84rem', lineHeight: 1.55 }}>
                  <div>Empresa: <strong>{d.retiro.empresa_transporte}</strong></div>
                  <div>Guía: <span className="mono">{d.retiro.codigo_despacho || '-'}</span></div>
                  <div>Patente: <span className="mono">{d.retiro.patente_vehiculo || '-'}</span></div>
                  <div>Conductor: {d.retiro.nombre_conductor || '-'}</div>
                  <div>Fecha: {formatFecha(d.retiro.fecha_retiro)}</div>
                </div>
              ) : (
                <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Aún no retirado de bodega.
                </div>
              )}
            </div>

            <div
              style={{
                border: '1px solid var(--border)',
                borderRadius: '12px',
                padding: '0.9rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.5rem' }}>
                <PackageCheck size={16} />
                <strong>Confirmación de Recepción</strong>
              </div>
              {d.recepcion ? (
                <div style={{ fontSize: '0.84rem', lineHeight: 1.55 }}>
                  <div>Recibido por: <strong>{d.recepcion.recibido_por}</strong></div>
                  <div>Conformidad: <strong>{d.recepcion.conformidad_display}</strong></div>
                  <div>Fecha: {formatFecha(d.recepcion.fecha_recepcion)}</div>
                  {d.recepcion.observacion && <div>Obs: {d.recepcion.observacion}</div>}
                </div>
              ) : (
                <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Pendiente de recepción en destino.
                </div>
              )}
            </div>
          </div>

          {d.estado === 'DESPACHADA' && onConfirmarRecepcion && (
            <div style={{ marginTop: '1.15rem', display: 'flex', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn btn-success"
                onClick={() => onConfirmarRecepcion(orden.kind, d.id)}
              >
                <CheckCircle2 size={16} /> Confirmar Recepción en Destino
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
