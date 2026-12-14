import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, RefreshCw, Truck, X } from 'lucide-react';
import { bodegaApi } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { ConfirmacionRetiro, DespachoPendiente } from '../types/api';
import { formatApiError, formatFecha } from '../utils/format';

interface Props {
  notify: (type: 'success' | 'error', text: string) => void;
}

export function TransportePortal({ notify }: Props) {
  const [despachos, setDespachos] = useState<DespachoPendiente[]>([]);
  const [retiros, setRetiros] = useState<ConfirmacionRetiro[]>([]);
  const [loading, setLoading] = useState(true);

  const [filtroTipo, setFiltroTipo] = useState('');
  const [filtroDestino, setFiltroDestino] = useState('');

  // Modal de confirmación de retiro (Endpoint 9)
  const [seleccionado, setSeleccionado] = useState<DespachoPendiente | null>(null);
  const [empresaTransporte, setEmpresaTransporte] = useState('Transportes Chilexpress');
  const [codigoGuia, setCodigoGuia] = useState('');
  const [patente, setPatente] = useState('');
  const [conductor, setConductor] = useState('');
  const [rutConductor, setRutConductor] = useState('');
  const [observacion, setObservacion] = useState('');
  const [enviando, setEnviando] = useState(false);

  const cargarDatos = useCallback(async () => {
    setLoading(true);
    try {
      const [despRes, retRes] = await Promise.all([
        bodegaApi.getDespachosPendientes({
          tipo: filtroTipo || undefined,
          destino: filtroDestino || undefined,
          page_size: 50,
        }),
        bodegaApi.getConfirmacionesRetiro({ page_size: 20 }),
      ]);
      setDespachos(despRes.results);
      setRetiros(retRes.results);
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, [filtroTipo, filtroDestino, notify]);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const abrirModalRetiro = (d: DespachoPendiente) => {
    setSeleccionado(d);
    setCodigoGuia(`GUIA-${d.codigo_despacho}`);
    setObservacion('');
  };

  const confirmarRetiro = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!seleccionado) return;
    setEnviando(true);
    try {
      const res = await bodegaApi.confirmarRetiro({
        tipo_orden: seleccionado.tipo_orden,
        orden_id: seleccionado.orden_id,
        empresa_transporte: empresaTransporte,
        codigo_despacho: codigoGuia,
        patente_vehiculo: patente,
        nombre_conductor: conductor,
        rut_conductor: rutConductor,
        observacion,
      });
      notify(
        'success',
        `Retiro confirmado para ${seleccionado.codigo_despacho}. Se generaron ${res.movimientos_egreso_generados ?? 0} movimiento(s) de egreso.`
      );
      setSeleccionado(null);
      setPatente('');
      setConductor('');
      setRutConductor('');
      await cargarDatos();
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div>
      {/* Endpoint 8: Despachos Pendientes */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Truck size={18} color="var(--primary)" />
            <strong>Despachos Preparados para Retiro</strong>
            <span className="badge badge-neutral mono">GET /api/v1/despachos-pendientes/</span>
          </div>
          <div className="toolbar">
            <select
              className="select"
              style={{ width: 170 }}
              value={filtroTipo}
              onChange={(e) => setFiltroTipo(e.target.value)}
            >
              <option value="">Todos los tipos</option>
              <option value="SOLICITUD">Solo Sucursales</option>
              <option value="TRANSFERENCIA">Solo Bodegas</option>
            </select>
            <input
              type="text"
              className="input"
              style={{ width: 200 }}
              placeholder="Filtrar destino o ciudad..."
              value={filtroDestino}
              onChange={(e) => setFiltroDestino(e.target.value)}
            />
            <button type="button" className="btn btn-outline btn-sm" onClick={() => void cargarDatos()}>
              <RefreshCw size={14} />
            </button>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Código</th>
                <th>Tipo</th>
                <th>Destino</th>
                <th>Productos Preparados</th>
                <th>Total</th>
                <th>Estado</th>
                <th>Acción</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="empty-state">Consultando despachos preparados...</td></tr>
              ) : despachos.length === 0 ? (
                <tr><td colSpan={7} className="empty-state">No hay despachos pendientes de retiro.</td></tr>
              ) : (
                despachos.map((d) => (
                  <tr key={d.codigo_despacho}>
                    <td className="mono"><strong>{d.codigo_despacho}</strong></td>
                    <td>
                      <span className="badge badge-neutral">{d.tipo_orden}</span>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{d.destino.nombre}</div>
                      <small style={{ color: 'var(--text-muted)' }}>
                        {d.destino.ciudad} · {d.destino.direccion || 'Sin dirección'}
                      </small>
                    </td>
                    <td>
                      {d.items.map((item) => (
                        <div key={item.sku} style={{ fontSize: '0.82rem' }}>
                          <span className="mono">{item.sku}</span> — {item.nombre} (<strong>x{item.cantidad}</strong>)
                        </div>
                      ))}
                    </td>
                    <td><strong>{d.total_unidades} uds.</strong></td>
                    <td><StatusBadge value={d.estado} label={d.estado_display} /></td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => abrirModalRetiro(d)}
                      >
                        <CheckCircle2 size={14} /> Confirmar Retiro
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Historial de Confirmaciones de Retiro */}
      <div className="card">
        <div className="card-header">
          <strong>Historial de Retiros Confirmados</strong>
          <span className="badge badge-neutral mono">POST /api/v1/confirmaciones-retiro/</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Orden</th>
                <th>Empresa Transporte</th>
                <th>Guía / Código</th>
                <th>Patente</th>
                <th>Conductor</th>
                <th>Fecha Retiro</th>
              </tr>
            </thead>
            <tbody>
              {retiros.length === 0 ? (
                <tr><td colSpan={6} className="empty-state">Sin retiros registrados aún.</td></tr>
              ) : (
                retiros.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.tipo_orden} #{r.orden_id}</td>
                    <td><strong>{r.empresa_transporte}</strong></td>
                    <td className="mono">{r.codigo_despacho || '-'}</td>
                    <td className="mono">{r.patente_vehiculo || '-'}</td>
                    <td>{r.nombre_conductor || '-'}</td>
                    <td>{formatFecha(r.fecha_retiro)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Confirmación Retiro */}
      {seleccionado && (
        <div className="modal-backdrop" onClick={() => setSeleccionado(null)}>
          <div className="modal-card" style={{ maxWidth: 520 }} onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <div>
                <h3 style={{ margin: 0 }}>Confirmar Retiro {seleccionado.codigo_despacho}</h3>
                <small style={{ color: 'var(--text-muted)' }}>
                  Destino: {seleccionado.destino.nombre} ({seleccionado.total_unidades} uds.)
                </small>
              </div>
              <button type="button" className="btn btn-outline btn-sm" onClick={() => setSeleccionado(null)}>
                <X size={16} />
              </button>
            </div>
            <form className="card-body" onSubmit={confirmarRetiro}>
              <div className="form-group">
                <label className="form-label">Empresa de Transporte *</label>
                <input
                  type="text"
                  className="input"
                  value={empresaTransporte}
                  onChange={(e) => setEmpresaTransporte(e.target.value)}
                  required
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Código Guía / Despacho</label>
                  <input
                    type="text"
                    className="input"
                    value={codigoGuia}
                    onChange={(e) => setCodigoGuia(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Patente Vehículo</label>
                  <input
                    type="text"
                    className="input"
                    placeholder="Ej: ABCD-12"
                    value={patente}
                    onChange={(e) => setPatente(e.target.value)}
                  />
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div className="form-group">
                  <label className="form-label">Nombre Conductor</label>
                  <input
                    type="text"
                    className="input"
                    placeholder="Ej: Juan Pérez"
                    value={conductor}
                    onChange={(e) => setConductor(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">RUT Conductor</label>
                  <input
                    type="text"
                    className="input"
                    placeholder="Ej: 16.123.456-7"
                    value={rutConductor}
                    onChange={(e) => setRutConductor(e.target.value)}
                  />
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Observación</label>
                <textarea
                  className="textarea"
                  rows={2}
                  value={observacion}
                  onChange={(e) => setObservacion(e.target.value)}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem' }}>
                <button type="button" className="btn btn-outline" onClick={() => setSeleccionado(null)}>
                  Cancelar
                </button>
                <button type="submit" className="btn btn-primary" disabled={enviando}>
                  {enviando ? 'Confirmando...' : 'Registrar Retiro y Descontar Stock'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
