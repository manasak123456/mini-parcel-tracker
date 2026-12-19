export type ParcelStatus =
  | 'PENDING'
  | 'PACKED'
  | 'SHIPPED'
  | 'DELIVERED'
  | 'CANCELLED';

export const ALL_STATUSES: ParcelStatus[] = [
  'PENDING',
  'PACKED',
  'SHIPPED',
  'DELIVERED',
  'CANCELLED',
];

export const ALLOWED_TRANSITIONS: Record<ParcelStatus, ParcelStatus[]> = {
  PENDING: ['PACKED', 'CANCELLED'],
  PACKED: ['SHIPPED', 'CANCELLED'],
  SHIPPED: ['DELIVERED'],
  DELIVERED: [],
  CANCELLED: [],
};

export interface Parcel {
  id: number;
  tracking_number: string;
  sender_name: string;
  receiver_name: string;
  destination: string;
  status: ParcelStatus;
  created_at: string;
  updated_at: string;
}

export interface ParcelCreatePayload {
  tracking_number: string;
  sender_name: string;
  receiver_name: string;
  destination: string;
}

export interface ParcelListResponse {
  items: Parcel[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}