import {
  Parcel,
  ParcelCreatePayload,
  ParcelListResponse,
  ParcelStatus,
} from './types';

const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://localhost:8000';

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === 'string') {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail
        .map((err: { msg?: string }) => err.msg || 'ข้อมูลไม่ถูกต้อง')
        .join(', ');
    }
  } catch {
    // fallback ด้านล่างหากไม่ใช่ JSON
  }
  return `เกิดข้อผิดพลาดจากเซิร์ฟเวอร์ (HTTP ${response.status})`;
}

export async function fetchParcels(
  page: number,
  pageSize: number,
  statusFilter: ParcelStatus | ''
): Promise<ParcelListResponse> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (statusFilter) {
    params.set('status', statusFilter);
  }

  const res = await fetch(`${API_BASE_URL}/parcels?${params.toString()}`);
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function createParcel(
  payload: ParcelCreatePayload
): Promise<Parcel> {
  const res = await fetch(`${API_BASE_URL}/parcels`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchParcelDetail(
  id: number
): Promise<{ parcel: Parcel; cacheStatus: string }> {
  const res = await fetch(`${API_BASE_URL}/parcels/${id}`);
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  const cacheStatus = res.headers.get('X-Cache') || 'N/A';
  const parcel: Parcel = await res.json();
  return { parcel, cacheStatus };
}

export async function updateParcelStatus(
  id: number,
  status: ParcelStatus
): Promise<Parcel> {
  const res = await fetch(`${API_BASE_URL}/parcels/${id}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}