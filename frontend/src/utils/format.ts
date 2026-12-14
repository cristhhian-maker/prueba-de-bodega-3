import { ApiClientError } from '../api/client';

export function formatCLP(value: number): string {
  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatFecha(iso: string): string {
  if (!iso) return '-';
  return new Intl.DateTimeFormat('es-CL', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(iso));
}

export function formatApiError(err: unknown): string {
  if (err instanceof ApiClientError) {
    if (err.errors && 'productos_sin_stock' in err.errors) {
      const lista = err.errors.productos_sin_stock as Array<{
        sku: string;
        solicitado: number;
        stock_disponible: number;
      }>;
      const detalle = lista
        .map((p) => `${p.sku} (solicitado ${p.solicitado}, disponible ${p.stock_disponible})`)
        .join('; ');
      return `${err.message} Detalle: ${detalle}`;
    }
    return err.message;
  }
  if (err instanceof Error) return err.message;
  return 'Ocurrió un error inesperado.';
}
