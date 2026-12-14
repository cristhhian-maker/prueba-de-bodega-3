import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, PackageCheck, RefreshCw } from 'lucide-react';
import { bodegaApi } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ConfirmacionRecepcion, Solicitud, Transferencia } from '../types/api';
import { formatApiError, formatFecha } from '../utils/format';

interface Props {
  notify: (type: 'success' | 'error', text: string) => void;
  onConfirmarRecepcionDirecta: (tipo: 'SOLICITUD' | 'TRANSFERENCIA', id: number, onDone: () => void) => void;
}

export function RecepcionesPortal({ notify, onConfirmarRecepcionDirecta }: Props) {
  const [solicitudesDespachadas, setSolicitudesDespachadas] = useState<Solicitud[]>([]);
  const [transferenciasDespachadas, setTransferenciasDespachadas] = useState<Transferencia[]>([]);
  const [recepciones, setRecepciones] = useState<ConfirmacionRecepcion[]>([]);
  const [loading, setLoading] = useState(true);

  const cargarDatos = useCallback(async () => {
    setLoading(true);
    try {
      const [solRes, trfRes, recRes] = await Promise.all([
        bodegaApi.getSolicitudes({ estado: 'DESPACHADA', page_size: 30 }),
        bodegaApi.getTransferencias({ estado: 'DESPACHADA', page_size: 30 }),
        bodegaApi.getConfirmacionesRecepcion({ page_size: 30 }),
      ]);
      setSolicitudesDespachadas(solRes.results);
      setTransferenciasDespachadas(trfRes.results);
      setRecepciones(recRes.results);
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const ordenesEnTransito = [
    ...solicitudesDespachadas.map((s) => ({
      tipo: 'SOLICITUD' as const,
      id: s.id,
      destino: s.sucursal.nombre,
      ciudad: s.sucursal.ciudad,
      unidades: s.total_unidades,
      fechaRetiro: s.retiro?.fecha_retiro ?? s.fecha_actualizacion,
      transporte: s.retiro?.empresa_transporte ?? 'Despacho interno / web',
      estado: s.estado,
      estadoDisplay: s.estado_display,
    })),
    ...transferenciasDespachadas.map((t) => ({
      tipo: 'TRANSFERENCIA' as const,
      id: t.id,
      destino: t.bodega_destino.nombre,
      ciudad: t.bodega_destino.ciudad,
      unidades: t.total_unidades,
      fechaRetiro: t.retiro?.fecha_retiro ?? t.fecha_actualizacion,
      transporte: t.retiro?.empresa_transporte ?? 'Sin registro de transporte',
      estado: t.estado,
      estadoDisplay: t.estado_display,
    })),
  ];

  return (
    <div>
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <PackageCheck size={18} color="var(--primary)" />
            <strong>Órdenes Despachadas Pendientes de Recepción</strong>
            <span className="badge badge-neutral mono">POST /api/v1/confirmaciones-recepcion/</span>
          </div>
          <button type="button" className="btn btn-outline btn-sm" onClick={() => void cargarDatos()}>
            <RefreshCw size={14} /> Actualizar
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Orden</th>
                <th>Destino</th>
                <th>Transporte</th>
                <th>Unidades</th>
                <th>Estado</th>
                <th>Acción</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="empty-state">Cargando órdenes en tránsito...</td></tr>
              ) : ordenesEnTransito.length === 0 ? (
                <tr><td colSpan={6} className="empty-state">No hay órdenes despachadas pendientes de recepción.</td></tr>
              ) : (
                ordenesEnTransito.map((o) => (
                  <tr key={`${o.tipo}-${o.id}`}>
                    <td className="mono"><strong>{o.tipo} #{o.id}</strong></td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{o.destino}</div>
                      <small style={{ color: 'var(--text-muted)' }}>{o.ciudad}</small>
                    </td>
                    <td>
                      <div>{o.transporte}</div>
                      <small style={{ color: 'var(--text-muted)' }}>{formatFecha(o.fechaRetiro)}</small>
                    </td>
                    <td>{o.unidades} uds.</td>
                    <td><StatusBadge value={o.estado} label={o.estadoDisplay} /></td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        onClick={() =>
                          onConfirmarRecepcionDirecta(o.tipo, o.id, () => void cargarDatos())
                        }
                      >
                        <CheckCircle2 size={14} /> Confirmar Recepción
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <strong>Historial de Recepciones Confirmadas</strong>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Orden</th>
                <th>Recibido Por</th>
                <th>Conformidad</th>
                <th>Observación</th>
                <th>Fecha Recepción</th>
              </tr>
            </thead>
            <tbody>
              {recepciones.length === 0 ? (
                <tr><td colSpan={5} className="empty-state">Sin recepciones confirmadas aún.</td></tr>
              ) : (
                recepciones.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.tipo_orden} #{r.orden_id}</td>
                    <td><strong>{r.recibido_por}</strong></td>
                    <td>
                      <span
                        className={`badge ${
                          r.conformidad === 'COMPLETA' ? 'badge-success' : 'badge-warning'
                        }`}
                      >
                        {r.conformidad_display}
                      </span>
                    </td>
                    <td>{r.observacion || '-'}</td>
                    <td>{formatFecha(r.fecha_recepcion)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
