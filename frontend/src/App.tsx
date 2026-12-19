import { FormEvent, useCallback, useEffect, useState } from 'react';
import {
  createParcel,
  fetchParcelDetail,
  fetchParcels,
  updateParcelStatus,
} from './api';
import {
  ALL_STATUSES,
  ALLOWED_TRANSITIONS,
  Parcel,
  ParcelStatus,
} from './types';
import './App.css';

const PAGE_SIZE = 5;

function formatDate(isoString: string): string {
  return new Date(isoString).toLocaleString('th-TH');
}

export default function App() {
  // รายการพัสดุ + Pagination + Filter
  const [parcels, setParcels] = useState<Parcel[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState<ParcelStatus | ''>('');

  // สถานะ Loading และข้อความแจ้งเตือน
  const [loadingList, setLoadingList] = useState(false);
  const [creating, setCreating] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // ค่าที่เลือกใน Dropdown เปลี่ยนสถานะของแต่ละแถว
  const [selectedStatuses, setSelectedStatuses] = useState<
    Record<number, ParcelStatus>
  >({});

  // ฟอร์มสร้างพัสดุใหม่
  const [trackingNumber, setTrackingNumber] = useState('');
  const [senderName, setSenderName] = useState('');
  const [receiverName, setReceiverName] = useState('');
  const [destination, setDestination] = useState('');

  // รายละเอียดพัสดุรายตัว (เรียก GET /parcels/:id เพื่อทดสอบ Redis Cache)
  const [detailParcel, setDetailParcel] = useState<Parcel | null>(null);
  const [detailCache, setDetailCache] = useState<string>('');
  const [loadingDetail, setLoadingDetail] = useState(false);

  const loadParcels = useCallback(async () => {
    setLoadingList(true);
    try {
      const data = await fetchParcels(page, PAGE_SIZE, statusFilter);
      setParcels(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);

      // ตั้งค่าเริ่มต้นใน Dropdown ของแต่ละแถวเป็นสถานะถัดไปที่อนุญาต
      const nextSelections: Record<number, ParcelStatus> = {};
      for (const item of data.items) {
        const allowed = ALLOWED_TRANSITIONS[item.status];
        nextSelections[item.id] =
          allowed.length > 0 ? allowed[0] : item.status;
      }
      setSelectedStatuses(nextSelections);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'ไม่สามารถโหลดรายการพัสดุได้'
      );
    } finally {
      setLoadingList(false);
    }
  }, [page, statusFilter]);

  useEffect(() => {
    loadParcels();
  }, [loadParcels]);

  async function handleCreateSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    if (
      !trackingNumber.trim() ||
      !senderName.trim() ||
      !receiverName.trim() ||
      !destination.trim()
    ) {
      setErrorMsg('กรุณากรอกข้อมูลให้ครบทุกช่อง');
      return;
    }

    setCreating(true);
    try {
      const created = await createParcel({
        tracking_number: trackingNumber.trim(),
        sender_name: senderName.trim(),
        receiver_name: receiverName.trim(),
        destination: destination.trim(),
      });
      setSuccessMsg(
        `สร้างพัสดุ ${created.tracking_number} สำเร็จ (สถานะเริ่มต้น: ${created.status})`
      );
      setTrackingNumber('');
      setSenderName('');
      setReceiverName('');
      setDestination('');

      if (page === 1) {
        await loadParcels();
      } else {
        setPage(1);
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'ไม่สามารถสร้างรายการพัสดุได้'
      );
    } finally {
      setCreating(false);
    }
  }

  async function handleStatusUpdate(parcel: Parcel) {
    const targetStatus = selectedStatuses[parcel.id];
    if (!targetStatus) return;

    setErrorMsg(null);
    setSuccessMsg(null);
    setUpdatingId(parcel.id);
    try {
      const updated = await updateParcelStatus(parcel.id, targetStatus);
      setSuccessMsg(
        `อัปเดตสถานะ ${updated.tracking_number} เป็น ${updated.status} สำเร็จ`
      );
      if (detailParcel && detailParcel.id === parcel.id) {
        setDetailParcel(updated);
        setDetailCache('INVALIDATED (ล้าง Cache แล้ว)');
      }
      await loadParcels();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'ไม่สามารถอัปเดตสถานะได้'
      );
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleViewDetail(parcelId: number) {
    setErrorMsg(null);
    setLoadingDetail(true);
    try {
      const { parcel, cacheStatus } = await fetchParcelDetail(parcelId);
      setDetailParcel(parcel);
      setDetailCache(cacheStatus);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'ไม่สามารถดึงรายละเอียดพัสดุได้'
      );
    } finally {
      setLoadingDetail(false);
    }
  }

  return (
    <div className="container">
      <header className="header">
        <h1>Mini Parcel &amp; Status Tracker</h1>
        <p>ระบบบันทึกและติดตามสถานะพัสดุ (FastAPI + PostgreSQL + Redis + React)</p>
      </header>

      {errorMsg && (
        <div className="alert alert-error" role="alert">
          <span>{errorMsg}</span>
          <button onClick={() => setErrorMsg(null)} aria-label="ปิด">
            ✕
          </button>
        </div>
      )}

      {successMsg && (
        <div className="alert alert-success" role="status">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg(null)} aria-label="ปิด">
            ✕
          </button>
        </div>
      )}

      {/* ส่วนที่ 1: ฟอร์มสร้างพัสดุใหม่ */}
      <section className="card">
        <h2>สร้างรายการพัสดุใหม่</h2>
        <form className="form-grid" onSubmit={handleCreateSubmit}>
          <div className="field">
            <label htmlFor="tracking">เลขพัสดุ (Tracking Number)</label>
            <input
              id="tracking"
              type="text"
              placeholder="เช่น TH-2026-0001"
              value={trackingNumber}
              onChange={(e) => setTrackingNumber(e.target.value)}
              disabled={creating}
            />
          </div>
          <div className="field">
            <label htmlFor="sender">ชื่อผู้ส่ง</label>
            <input
              id="sender"
              type="text"
              placeholder="เช่น สมชาย ใจดี"
              value={senderName}
              onChange={(e) => setSenderName(e.target.value)}
              disabled={creating}
            />
          </div>
          <div className="field">
            <label htmlFor="receiver">ชื่อผู้รับ</label>
            <input
              id="receiver"
              type="text"
              placeholder="เช่น สมหญิง รักดี"
              value={receiverName}
              onChange={(e) => setReceiverName(e.target.value)}
              disabled={creating}
            />
          </div>
          <div className="field">
            <label htmlFor="destination">ปลายทาง</label>
            <input
              id="destination"
              type="text"
              placeholder="เช่น นครราชสีมา"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              disabled={creating}
            />
          </div>
          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={creating}>
              {creating ? 'กำลังบันทึก...' : '+ สร้างพัสดุใหม่'}
            </button>
          </div>
        </form>
      </section>

      {/* ส่วนที่ 2: ตารางรายการพัสดุ + Filter + Pagination */}
      <section className="card">
        <div className="table-header">
          <h2>รายการพัสดุ ({total} รายการ)</h2>
          <div className="filter-group">
            <label htmlFor="status-filter">กรองสถานะ:</label>
            <select
              id="status-filter"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as ParcelStatus | '');
                setPage(1);
              }}
            >
              <option value="">ทั้งหมด</option>
              {ALL_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
            <button
              className="btn btn-secondary"
              onClick={loadParcels}
              disabled={loadingList}
            >
              {loadingList ? 'กำลังโหลด...' : 'รีเฟรช'}
            </button>
          </div>
        </div>

        {loadingList ? (
          <p className="empty-state">กำลังโหลดข้อมูลพัสดุ...</p>
        ) : parcels.length === 0 ? (
          <p className="empty-state">ยังไม่มีรายการพัสดุในเงื่อนไขนี้</p>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>เลขพัสดุ</th>
                  <th>ผู้ส่ง ➔ ผู้รับ</th>
                  <th>ปลายทาง</th>
                  <th>สถานะปัจจุบัน</th>
                  <th>เปลี่ยนสถานะ</th>
                  <th>รายละเอียด</th>
                </tr>
              </thead>
              <tbody>
                {parcels.map((parcel) => {
                  const allowed = ALLOWED_TRANSITIONS[parcel.status];
                  const isUpdating = updatingId === parcel.id;
                  return (
                    <tr key={parcel.id}>
                      <td>#{parcel.id}</td>
                      <td className="mono">{parcel.tracking_number}</td>
                      <td>
                        {parcel.sender_name} ➔ {parcel.receiver_name}
                      </td>
                      <td>{parcel.destination}</td>
                      <td>
                        <span className={`badge badge-${parcel.status.toLowerCase()}`}>
                          {parcel.status}
                        </span>
                      </td>
                      <td>
                        <div className="status-control">
                          <select
                            value={selectedStatuses[parcel.id] || parcel.status}
                            onChange={(e) =>
                              setSelectedStatuses((prev) => ({
                                ...prev,
                                [parcel.id]: e.target.value as ParcelStatus,
                              }))
                            }
                            disabled={isUpdating}
                          >
                            {ALL_STATUSES.map((st) => (
                              <option key={st} value={st}>
                                {st}
                                {allowed.includes(st) ? ' (อนุญาต)' : ''}
                              </option>
                            ))}
                          </select>
                          <button
                            className="btn btn-small"
                            onClick={() => handleStatusUpdate(parcel)}
                            disabled={isUpdating}
                          >
                            {isUpdating ? '...' : 'อัปเดต'}
                          </button>
                        </div>
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-small"
                          onClick={() => handleViewDetail(parcel.id)}
                          disabled={loadingDetail}
                        >
                          ดูข้อมูล
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        <div className="pagination">
          <button
            className="btn btn-secondary"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1 || loadingList}
          >
            ← หน้าก่อนหน้า
          </button>
          <span>
            หน้า {page} จาก {totalPages}
          </span>
          <button
            className="btn btn-secondary"
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page >= totalPages || loadingList}
          >
            หน้าถัดไป →
          </button>
        </div>
      </section>

      {/* ส่วนที่ 3: กล่องแสดงรายละเอียดพัสดุ + สถานะ Redis Cache */}
      {detailParcel && (
        <section className="card detail-card">
          <div className="table-header">
            <h2>รายละเอียดพัสดุ #{detailParcel.id}</h2>
            <div className="filter-group">
              <span className="cache-tag">Redis X-Cache: {detailCache}</span>
              <button
                className="btn btn-secondary btn-small"
                onClick={() => handleViewDetail(detailParcel.id)}
                disabled={loadingDetail}
              >
                {loadingDetail ? 'กำลังดึง...' : 'ดึงซ้ำ (ทดสอบ Cache)'}
              </button>
              <button
                className="btn btn-secondary btn-small"
                onClick={() => setDetailParcel(null)}
              >
                ปิด
              </button>
            </div>
          </div>
          <div className="detail-grid">
            <div><strong>เลขพัสดุ:</strong> {detailParcel.tracking_number}</div>
            <div><strong>สถานะ:</strong> {detailParcel.status}</div>
            <div><strong>ผู้ส่ง:</strong> {detailParcel.sender_name}</div>
            <div><strong>ผู้รับ:</strong> {detailParcel.receiver_name}</div>
            <div><strong>ปลายทาง:</strong> {detailParcel.destination}</div>
            <div><strong>สร้างเมื่อ:</strong> {formatDate(detailParcel.created_at)}</div>
            <div><strong>อัปเดตล่าสุด:</strong> {formatDate(detailParcel.updated_at)}</div>
          </div>
        </section>
      )}
    </div>
  );
}