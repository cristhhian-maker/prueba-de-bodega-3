import { useCallback, useRef, useState } from 'react';
import {
  ArrowLeftRight,
  ExternalLink,
  PackageCheck,
  Store,
  Truck,
  Warehouse,
  X,
} from 'lucide-react';
import { bodegaApi } from './api/client';
import { ToastContainer, type ToastMessage } from './components/Toast';
import { OtraBodegaPortal } from './pages/OtraBodegaPortal';
import { RecepcionesPortal } from './pages/RecepcionesPortal';
import { SucursalPortal } from './pages/SucursalPortal';
import { TransportePortal } from './pages/TransportePortal';
import type { TipoOrden } from './types/api';
import { formatApiError } from './utils/format';

type TabKey = 'sucursal' | 'bodega' | 'transporte' | 'recepciones';

const TAB_META: Record<TabKey, { title: string; subtitle: string; endpoints: string }> = {
  sucursal: {
    title: 'Cliente: Sucursal',
    subtitle: 'Catálogo de abastecimiento, consulta de stock por SKU y solicitudes de reposición',
    endpoints: 'Endpoints 1, 2, 3, 4 y 10',
  },
  bodega: {
    title: 'Cliente: Otra Bodega',
    subtitle: 'Consulta de inventario disponible y transferencias entre bodegas',
    endpoints: 'Endpoints 5, 6, 7 y 10',
  },
  transporte: {
    title: 'Cliente: Empresa de Transporte',
    subtitle: 'Despachos preparados para retiro y registro de confirmación de retiro',
    endpoints: 'Endpoints 8 y 9',
  },
  recepciones: {
    title: 'Confirmaciones de Recepción',
    subtitle: 'Cierre de ciclo en Sucursal u Otra Bodega para órdenes despachadas',
    endpoints: 'Endpoint 10',
  },
};

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('sucursal');
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const toastSeq = useRef(1);

  // Modal global para confirmar recepción (Endpoint 10)
  const [recepcionTarget, setRecepcionTarget] = useState<{
    tipo: TipoOrden;
    id: number;
    onDone: () => void;
  } | null>(null);
  const [recibidoPor, setRecibidoPor] = useState('');
  const [conformidad, setConformidad] = useState<'COMPLETA' | 'PARCIAL'>('COMPLETA');
  const [obsRecepcion, setObsRecepcion] = useState('');
  const [enviandoRecepcion, setEnviandoRecepcion] = useState(false);

  const notify = useCallback((type: 'success' | 'error', text: string) => {
    const id = toastSeq.current++;
    setToasts((prev) => [...prev, { id, type, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5500);
  }, []);

  const abrirModalRecepcion = useCallback(
    (tipo: TipoOrden, id: number, onDone: () => void) => {
      setRecepcionTarget({ tipo, id, onDone });
      setRecibidoPor('');
      setConformidad('COMPLETA');
      setObsRecepcion('');
    },
    []
  );

  const enviarRecepcion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recepcionTarget) return;
    setEnviandoRecepcion(true);
    try {
      await bodegaApi.confirmarRecepcion({
        tipo_orden: recepcionTarget.tipo,
        orden_id: recepcionTarget.id,
        recibido_por: recibidoPor,
        conformidad,
        observacion: obsRecepcion,
      });
      notify(
        'success',
        `Recepción confirmada para ${recepcionTarget.tipo} #${recepcionTarget.id}.`
      );
      const callback = recepcionTarget.onDone;
      setRecepcionTarget(null);
      callback();
    } catch (err) {
      notify('error', formatApiError(err));
    } finally {
      setEnviandoRecepcion(false);
    }
  };

  const meta = TAB_META[activeTab];

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-logo">
            <Warehouse size={22} />
          </div>
          <div>
            <div className="brand-font" style={{ fontWeight: 800, fontSize: '1.12rem' }}>
              MusicPro Bodega
            </div>
            <small style={{ color: '#94a3b8', fontSize: '0.73rem' }}>
              FRONTEND REACT · API v1
            </small>
          </div>
        </div>

        <div className="sidebar-section">Sistemas Clientes</div>

        <button
          type="button"
          className={`nav-btn ${activeTab === 'sucursal' ? 'active' : ''}`}
          onClick={() => setActiveTab('sucursal')}
        >
          <Store size={18} />
          <span>Sucursal</span>
          <span className="nav-meta">1-4</span>
        </button>

        <button
          type="button"
          className={`nav-btn ${activeTab === 'bodega' ? 'active' : ''}`}
          onClick={() => setActiveTab('bodega')}
        >
          <ArrowLeftRight size={18} />
          <span>Otra Bodega</span>
          <span className="nav-meta">5-7</span>
        </button>

        <button
          type="button"
          className={`nav-btn ${activeTab === 'transporte' ? 'active' : ''}`}
          onClick={() => setActiveTab('transporte')}
        >
          <Truck size={18} />
          <span>Transporte</span>
          <span className="nav-meta">8-9</span>
        </button>

        <button
          type="button"
          className={`nav-btn ${activeTab === 'recepciones' ? 'active' : ''}`}
          onClick={() => setActiveTab('recepciones')}
        >
          <PackageCheck size={18} />
          <span>Recepciones</span>
          <span className="nav-meta">10</span>
        </button>

        <div className="sidebar-footer">
          <a
            href="http://127.0.0.1:8000/api/v1/docs/"
            target="_blank"
            rel="noreferrer"
            className="ext-link"
          >
            <ExternalLink size={15} /> Swagger API v1
          </a>
          <a
            href="http://127.0.0.1:8000/"
            target="_blank"
            rel="noreferrer"
            className="ext-link"
          >
            <ExternalLink size={15} /> Panel Django Bodega
          </a>
        </div>
      </aside>

      {/* Main Content */}
      <div className="main-area">
        <header className="topbar">
          <div>
            <h2 style={{ margin: 0, fontSize: '1.25rem' }}>{meta.title}</h2>
            <small style={{ color: 'var(--text-muted)' }}>{meta.subtitle}</small>
          </div>
          <span className="badge badge-primary">{meta.endpoints}</span>
        </header>

        <main className="page-content">
          {activeTab === 'sucursal' && (
            <SucursalPortal
              notify={notify}
              onConfirmarRecepcionDirecta={abrirModalRecepcion}
            />
          )}
          {activeTab === 'bodega' && (
            <OtraBodegaPortal
              notify={notify}
              onConfirmarRecepcionDirecta={abrirModalRecepcion}
            />
          )}
          {activeTab === 'transporte' && <TransportePortal notify={notify} />}
          {activeTab === 'recepciones' && (
            <RecepcionesPortal
              notify={notify}
              onConfirmarRecepcionDirecta={abrirModalRecepcion}
            />
          )}
        </main>
      </div>

      {/* Modal Confirmación Recepción */}
      {recepcionTarget && (
        <div className="modal-backdrop" onClick={() => setRecepcionTarget(null)}>
          <div className="modal-card" style={{ maxWidth: 480 }} onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <div>
                <h3 style={{ margin: 0 }}>
                  Confirmar Recepción ({recepcionTarget.tipo} #{recepcionTarget.id})
                </h3>
                <small style={{ color: 'var(--text-muted)' }}>
                  POST /api/v1/confirmaciones-recepcion/
                </small>
              </div>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => setRecepcionTarget(null)}
              >
                <X size={16} />
              </button>
            </div>
            <form className="card-body" onSubmit={enviarRecepcion}>
              <div className="form-group">
                <label className="form-label">Recibido por *</label>
                <input
                  type="text"
                  className="input"
                  placeholder="Nombre del encargado en destino"
                  value={recibidoPor}
                  onChange={(e) => setRecibidoPor(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Conformidad</label>
                <select
                  className="select"
                  value={conformidad}
                  onChange={(e) => setConformidad(e.target.value as 'COMPLETA' | 'PARCIAL')}
                >
                  <option value="COMPLETA">Recepción Completa y Conforme</option>
                  <option value="PARCIAL">Recepción Parcial / Con Observaciones</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Observación</label>
                <textarea
                  className="textarea"
                  rows={2}
                  placeholder="Comentarios de entrega..."
                  value={obsRecepcion}
                  onChange={(e) => setObsRecepcion(e.target.value)}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem' }}>
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setRecepcionTarget(null)}
                >
                  Cancelar
                </button>
                <button type="submit" className="btn btn-success" disabled={enviandoRecepcion}>
                  {enviandoRecepcion ? 'Confirmando...' : 'Confirmar Recepción'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ToastContainer
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}
export default App;
