import { Alert, Button, Empty, Input, Skeleton, Table, Tag, Typography } from 'antd';
import { ArrowRight, ScanBarcode, Search, ShieldCheck, Wrench } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { partsApi } from '../../api/partsApi';
import {
  DEVICE_STATUS_META,
  IMEI_15_REGEX,
  formatDateTimeVi,
  formatVnd,
  getPartCategoryMeta,
  humanizeApiMessage,
  normalizeScannerValue,
} from '../../constants/deviceMeta';
import { useDevFixtureModule } from '../../hooks/useDevFixtureModule';

const loadPartsDevFixtures = () =>
  import.meta.env.DEV ? import('./partsDevFixtures') : Promise.resolve(null);

function LookupMetric({ label, value, caption, highlighted = false }) {
  return (
    <div
      style={{
        border: highlighted ? '1px solid #99F6E4' : '1px solid var(--border-hairline)',
        backgroundColor: highlighted ? '#F0FDFA' : '#F8FAFC',
        borderRadius: 10,
        padding: '12px 14px',
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        minWidth: 0,
      }}
    >
      <span
        style={{
          fontSize: 12.5,
          fontWeight: 500,
          color: highlighted ? '#115E59' : 'var(--text-secondary)',
        }}
      >
        {label}
      </span>
      <span
        className="tabular-nums"
        style={{
          fontSize: 16.5,
          fontWeight: 700,
          color: highlighted ? '#0F766E' : 'var(--text-primary)',
          overflowWrap: 'anywhere',
          lineHeight: 1.35,
        }}
      >
        {value}
      </span>
      {caption ? (
        <span style={{ fontSize: 12, color: 'var(--text-muted)', overflowWrap: 'anywhere' }}>
          {caption}
        </span>
      ) : null}
    </div>
  );
}

export function ImeiReplacementLookupTab({
  devMode = 'live',
  initialImei = '',
  onImeiSearched,
}) {
  const [imeiInput, setImeiInput] = useState(initialImei);
  const [validationError, setValidationError] = useState(null);
  const devFixtures = useDevFixtureModule(devMode !== 'live', loadPartsDevFixtures);
  const worstCaseImeiReplacements = import.meta.env.DEV
    ? devFixtures?.WORST_CASE_IMEI_REPLACEMENTS || null
    : null;
  const [lookupState, setLookupState] = useState({
    loading: false,
    queriedImei: '',
    data: null,
    notFound: false,
    error: null,
  });
  const lastQueriedImeiRef = useRef('');

  const runLookup = useCallback(
    async (rawImei, { syncUrl = true } = {}) => {
      const cleaned = normalizeScannerValue(rawImei);
      setImeiInput(cleaned);
      setValidationError(null);

      if (!IMEI_15_REGEX.test(cleaned)) {
        setValidationError('Vui lòng nhập hoặc quét đủ đúng 15 chữ số IMEI (0–9).');
        return;
      }

      lastQueriedImeiRef.current = cleaned;
      if (syncUrl && onImeiSearched) {
        onImeiSearched(cleaned);
      }

      if (devMode !== 'live') {
        if (devMode === 'empty' || !worstCaseImeiReplacements) {
          setLookupState({
            loading: false,
            queriedImei: cleaned,
            data: null,
            notFound: devMode === 'empty',
            error: null,
          });
          return;
        }
        setLookupState({
          loading: false,
          queriedImei: cleaned,
          data: {
            ...worstCaseImeiReplacements,
            matched_imei: cleaned,
          },
          notFound: false,
          error: null,
        });
        return;
      }

      setLookupState((prev) => ({
        ...prev,
        loading: true,
        queriedImei: cleaned,
        notFound: false,
        error: null,
      }));

      try {
        const res = await partsApi.getReplacementsByImei(cleaned);
        setLookupState({
          loading: false,
          queriedImei: cleaned,
          data: res.data || null,
          notFound: !res.data,
          error: null,
        });
      } catch (err) {
        setLookupState({
          loading: false,
          queriedImei: cleaned,
          data: null,
          notFound: err.status === 404,
          error:
            err.status === 404
              ? null
              : humanizeApiMessage(err.message) || 'Chưa thể tra cứu lịch sử theo IMEI lúc này.',
        });
      }
    },
    [devMode, onImeiSearched, worstCaseImeiReplacements],
  );

  useEffect(() => {
    const cleanedInitial = normalizeScannerValue(initialImei);
    if (devMode === 'worst') {
      if (!worstCaseImeiReplacements) {
        return undefined;
      }
      const timer = window.setTimeout(() => {
        setImeiInput(worstCaseImeiReplacements.matched_imei);
        setValidationError(null);
        setLookupState({
          loading: false,
          queriedImei: worstCaseImeiReplacements.matched_imei,
          data: worstCaseImeiReplacements,
          notFound: false,
          error: null,
        });
      }, 0);
      return () => window.clearTimeout(timer);
    }
    if (devMode === 'empty') {
      const timer = window.setTimeout(() => {
        setImeiInput('353912345678909');
        setValidationError(null);
        setLookupState({
          loading: false,
          queriedImei: '353912345678909',
          data: null,
          notFound: true,
          error: null,
        });
      }, 0);
      return () => window.clearTimeout(timer);
    }
    if (
      !cleanedInitial ||
      !IMEI_15_REGEX.test(cleanedInitial) ||
      cleanedInitial === lastQueriedImeiRef.current
    ) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      runLookup(cleanedInitial, { syncUrl: false });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devMode, initialImei, runLookup, worstCaseImeiReplacements]);

  const result = lookupState.data;
  const latestStatusMeta = result?.latest_status
    ? DEVICE_STATUS_META[result.latest_status] || {
        label: result.latest_status,
        tagColor: 'default',
      }
    : null;

  const replacementColumns = [
    {
      title: 'Phiếu tiếp nhận',
      key: 'receipt',
      render: (_, row) => {
        const statusMeta = DEVICE_STATUS_META[row.device_status] || {
          label: row.device_status,
          tagColor: 'default',
        };
        return (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 145 }}>
            <Link
              to={`/admin/devices/${row.device_id}`}
              className="mono-nowrap"
              style={{ fontWeight: 600, fontSize: 13.5, color: '#0F766E' }}
            >
              {row.receipt_code}
            </Link>
            <Tag color={statusMeta.tagColor} style={{ margin: 0, width: 'fit-content' }}>
              {statusMeta.label}
            </Tag>
          </div>
        );
      },
    },
    {
      title: 'Linh kiện xuất kho',
      key: 'part',
      render: (_, row) => {
        const catMeta = getPartCategoryMeta(row.part_category);
        return (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 200 }}>
            <span style={{ fontWeight: 600, fontSize: 13.5, overflowWrap: 'anywhere' }}>
              {row.part_name}
            </span>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
              <span className="mono-code" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                {row.part_code}
              </span>
              {row.part_category ? (
                <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                  {catMeta.label}
                </Tag>
              ) : null}
            </div>
          </div>
        );
      },
    },
    {
      title: 'Chi phí & Số lượng',
      key: 'cost',
      render: (_, row) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 130 }}>
          <strong className="tabular-nums" style={{ fontSize: 13.5, color: '#0F766E' }}>
            {formatVnd(row.line_total_cost)}
          </strong>
          <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            {formatVnd(row.unit_cost_snapshot)} × {row.quantity}
          </span>
        </div>
      ),
    },
    {
      title: 'Tiến độ lắp đặt',
      key: 'completion',
      render: (_, row) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 165 }}>
          <Tag
            color={row.is_completed ? 'success' : 'orange'}
            style={{ margin: 0, width: 'fit-content', fontWeight: 500 }}
          >
            {row.is_completed ? 'Đã hoàn tất lắp đặt' : 'Đang chờ kỹ thuật viên lắp'}
          </Tag>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
            Duyệt xuất: {row.approved_by_name || 'Quản trị viên'}
          </div>
          {row.replaced_by_name ? (
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
              Kỹ thuật viên: {row.replaced_by_name}
            </div>
          ) : null}
        </div>
      ),
    },
    {
      title: 'Thời gian',
      dataIndex: 'replaced_at',
      key: 'replaced_at',
      render: (val) => (
        <span className="tabular-nums" style={{ fontSize: 13, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
          {formatDateTimeVi(val)}
        </span>
      ),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <section
        aria-label="Khung tìm kiếm lịch sử thay thế theo IMEI"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
          <ScanBarcode
            size={18}
            color="#0F766E"
            style={{ marginTop: 2, flexShrink: 0 }}
            aria-hidden="true"
          />
          <div>
            <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
              Tra cứu lịch sử thay thế linh kiện theo IMEI
            </Typography.Title>
            <Typography.Text style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
              Đưa con trỏ vào ô nhập và quét mã vạch USB hoặc gõ đủ 15 chữ số IMEI để xem toàn bộ linh kiện đã thay qua các lần thu mua.
            </Typography.Text>
          </div>
        </div>

        <div className="parts-imei-search-row">
          <Input
            aria-label="Mã IMEI 15 chữ số"
            value={imeiInput}
            maxLength={20}
            allowClear
            prefix={<Search size={15} color="#64748B" />}
            placeholder="Nhập hoặc quét 15 chữ số IMEI (ví dụ: 353912345678901)"
            className="mono-code"
            onChange={(e) => {
              setImeiInput(e.target.value);
              if (validationError) {
                setValidationError(null);
              }
            }}
            onPressEnter={() => runLookup(imeiInput)}
          />

          <Button
            type="primary"
            icon={<Search size={15} />}
            loading={lookupState.loading}
            onClick={() => runLookup(imeiInput)}
            className="app-touch-target wrap-text-btn"
            style={{ fontWeight: 600 }}
          >
            Tra cứu theo IMEI
          </Button>
        </div>

        {validationError ? (
          <Alert type="warning" showIcon title={validationError} />
        ) : null}

        <div
          style={{
            border: '1px solid #BAE6FD',
            backgroundColor: '#F0F9FF',
            borderRadius: 8,
            padding: '8px 12px',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            fontSize: 12.5,
            color: '#075985',
          }}
        >
          <ShieldCheck size={15} style={{ flexShrink: 0 }} aria-hidden="true" />
          <span>
            Kết quả tra cứu chỉ hiển thị thông số kỹ thuật và linh kiện thay thế của máy, ẩn hoàn toàn thông tin khách hàng.
          </span>
        </div>
      </section>

      {lookupState.loading ? (
        <div
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-hairline)',
            borderRadius: 12,
            padding: 20,
          }}
        >
          <Skeleton active paragraph={{ rows: 5 }} />
        </div>
      ) : lookupState.error ? (
        <Alert
          type="error"
          showIcon
          title="Không thể tra cứu lịch sử thay thế"
          description={lookupState.error}
          action={
            <Button size="small" onClick={() => runLookup(lookupState.queriedImei)}>
              Thử lại
            </Button>
          }
        />
      ) : lookupState.notFound ? (
        <div
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-hairline)',
            borderRadius: 12,
            padding: 28,
          }}
        >
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={`Chưa tìm thấy hồ sơ thiết bị nào mang mã IMEI ${lookupState.queriedImei} trong hệ thống.`}
          />
        </div>
      ) : result ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <section
            aria-label="Tổng quan thiết bị theo IMEI"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              padding: 18,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
            }}
          >
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 10,
              }}
            >
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  IMEI đối soát:{' '}
                  <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
                    {result.matched_imei}
                  </span>
                </div>
                <Typography.Title level={4} style={{ margin: '4px 0 0', fontSize: 16.5, overflowWrap: 'anywhere' }}>
                  {result.device_model?.brand} {result.device_model?.model_name} (
                  {result.device_model?.storage_capacity})
                </Typography.Title>
              </div>
              {latestStatusMeta ? (
                <Tag color={latestStatusMeta.tagColor} style={{ margin: 0, fontWeight: 600 }}>
                  Hồ sơ gần nhất: {result.latest_receipt_code} · {latestStatusMeta.label}
                </Tag>
              ) : null}
            </div>

            <div className="parts-lookup-grid">
              <LookupMetric
                label="Tổng chi phí linh kiện"
                value={formatVnd(result.total_replacement_cost)}
                caption="Cộng dồn từ các phiếu thay thế theo IMEI"
                highlighted
              />
              <LookupMetric
                label="Tổng lượt thay thế"
                value={`${result.total_replacements} linh kiện`}
                caption={`${result.completed_replacements} đã lắp xong · ${result.pending_replacements} đang chờ thợ`}
              />
              <LookupMetric
                label="Số lần tiếp nhận"
                value={`${result.matched_device_count} hồ sơ`}
                caption="Bao gồm các vòng đời thu mua lại (nếu có)"
              />
            </div>

            {Array.isArray(result.device_sessions) && result.device_sessions.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--text-primary)' }}>
                  Các hồ sơ thiết bị khớp mã IMEI
                </span>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {result.device_sessions.map((sess) => {
                    const sessMeta = DEVICE_STATUS_META[sess.status] || {
                      label: sess.status,
                      tagColor: 'default',
                    };
                    return (
                      <Link
                        key={sess.device_id}
                        to={`/admin/devices/${sess.device_id}`}
                        style={{
                          border: '1px solid var(--border-hairline)',
                          borderRadius: 10,
                          padding: '8px 12px',
                          backgroundColor: '#F8FAFC',
                          display: 'inline-flex',
                          flexWrap: 'wrap',
                          alignItems: 'center',
                          gap: 8,
                          textDecoration: 'none',
                          color: 'inherit',
                        }}
                      >
                        <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
                          {sess.receipt_code}
                        </span>
                        <Tag color={sessMeta.tagColor} style={{ margin: 0 }}>
                          {sessMeta.label}
                        </Tag>
                        <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                          {formatDateTimeVi(sess.created_at)}
                        </span>
                        <ArrowRight size={14} color="#0F766E" aria-hidden="true" />
                      </Link>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </section>

          <section
            aria-label="Danh sách lịch sử linh kiện đã thay thế"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              padding: 18,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Wrench size={17} color="#0F766E" aria-hidden="true" />
              <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                Chi tiết linh kiện đã xuất kho &amp; thay thế
              </Typography.Title>
            </div>

            {!Array.isArray(result.items) || result.items.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Thiết bị mang IMEI này chưa phát sinh thay thế linh kiện nào."
              />
            ) : (
              <>
                <div className="device-desktop-table">
                  <Table
                    rowKey="replacement_id"
                    columns={replacementColumns}
                    dataSource={result.items}
                    pagination={false}
                    scroll={{ x: 'max-content' }}
                  />
                </div>

                <div className="device-mobile-cards">
                  {result.items.map((row) => {
                    const statusMeta = DEVICE_STATUS_META[row.device_status] || {
                      label: row.device_status,
                      tagColor: 'default',
                    };
                    const catMeta = getPartCategoryMeta(row.part_category);
                    return (
                      <div
                        key={row.replacement_id}
                        style={{
                          border: '1px solid var(--border-hairline)',
                          borderRadius: 10,
                          padding: 14,
                          display: 'flex',
                          flexDirection: 'column',
                          gap: 8,
                        }}
                      >
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            justifyContent: 'space-between',
                            gap: 6,
                          }}
                        >
                          <Link
                            to={`/admin/devices/${row.device_id}`}
                            className="mono-nowrap"
                            style={{ fontWeight: 700, color: '#0F766E' }}
                          >
                            {row.receipt_code}
                          </Link>
                          <Tag color={statusMeta.tagColor} style={{ margin: 0 }}>
                            {statusMeta.label}
                          </Tag>
                        </div>

                        <div style={{ fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>
                          {row.part_name}
                        </div>

                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                          <span className="mono-code" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                            {row.part_code}
                          </span>
                          {row.part_category ? (
                            <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                              {catMeta.label}
                            </Tag>
                          ) : null}
                        </div>

                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            justifyContent: 'space-between',
                            gap: 6,
                            alignItems: 'center',
                          }}
                        >
                          <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                            {formatVnd(row.line_total_cost)} ({formatVnd(row.unit_cost_snapshot)} ×{' '}
                            {row.quantity})
                          </strong>
                          <Tag color={row.is_completed ? 'success' : 'orange'} style={{ margin: 0 }}>
                            {row.is_completed ? 'Đã hoàn tất' : 'Chờ thợ lắp'}
                          </Tag>
                        </div>

                        <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                          Duyệt xuất: {row.approved_by_name || 'Quản trị viên'} · Lắp đặt:{' '}
                          {row.replaced_by_name || 'Chưa hoàn tất'} ·{' '}
                          <span className="tabular-nums">{formatDateTimeVi(row.replaced_at)}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </section>
        </div>
      ) : null}
    </div>
  );
}
