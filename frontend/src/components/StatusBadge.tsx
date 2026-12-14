import type { EstadoOrden } from '../types/api';

interface Props {
  value: EstadoOrden | 'Normal' | 'Stock Bajo' | 'Agotado' | string;
  label?: string;
}

const BADGE_CLASS_MAP: Record<string, string> = {
  PENDIENTE: 'badge badge-warning',
  APROBADA: 'badge badge-info',
  PREPARADA: 'badge badge-primary',
  DESPACHADA: 'badge badge-info',
  RECIBIDA: 'badge badge-success',
  RECHAZADA: 'badge badge-danger',
  Normal: 'badge badge-success',
  'Stock Bajo': 'badge badge-warning',
  Agotado: 'badge badge-danger',
};

export function StatusBadge({ value, label }: Props) {
  const cls = BADGE_CLASS_MAP[value] ?? 'badge badge-neutral';
  return <span className={cls}>{label ?? value}</span>;
}
