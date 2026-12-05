import { Empty, Image, Input, Select, Skeleton, Tag, Typography } from 'antd';
import { Camera, Package, Search, ShieldAlert } from 'lucide-react';
import { useMemo, useState } from 'react';

import { resolveMediaUrl } from '../../api/client';
import {
  INSPECTION_RESULT_STATUS_META,
  formatVnd,
} from '../../constants/deviceMeta';

const STATUS_FILTER_PILLS = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'FAIL_REPLACE', label: 'Cần thay linh kiện' },
  { key: 'DEGRADED', label: 'Có hao mòn' },
  { key: 'PASS', label: 'Đạt chuẩn' },
];

function DefectEvidenceThumb({ url, criteriaName }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(url);

  if (!src) {
    return (
      <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
        Không có ảnh
      </span>
    );
  }

  if (broken) {
    return (
      <div
        style={{
          width: 64,
          height: 64,
          borderRadius: 8,
          border: '1px solid #FDE68A',
          backgroundColor: '#FFFBEB',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 3,
          padding: 4,
          color: '#B45309',
          textAlign: 'center',
          flexShrink: 0,
        }}
        title="Không tải được ảnh minh chứng lỗi"
      >
        <Camera size={15} aria-hidden="true" />
        <span style={{ fontSize: 10.5, lineHeight: 1.15 }}>Ảnh lỗi</span>
      </div>
    );
  }

  return (
    <div
      style={{
        width: 64,
        height: 64,
        borderRadius: 8,
        overflow: 'hidden',
        border: '1px solid var(--border-hairline)',
        backgroundColor: '#0F172A',
        flexShrink: 0,
      }}
    >
      <Image
        src={src}
        alt={`Ảnh minh chứng kiểm định: ${criteriaName}`}
        width={64}
        height={64}
        style={{ width: 64, height: 64, objectFit: 'cover', display: 'block' }}
        preview={{ cover: 'Xem' }}
        onError={() => setBroken(true)}
      />
    </div>
  );
}

function SuggestedPartBadge({ part }) {
  if (!part) {
    return (
      <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
        Không cần linh kiện thay thế
      </span>
    );
  }
  const stock = Number(part.stock_quantity ?? 0);
  const outOfStock = Boolean(part.is_out_of_stock || stock <= 0);

  return (
    <div
      style={{
        border: '1px solid var(--border-hairline)',
        backgroundColor: '#F8FAFC',
        borderRadius: 8,
        padding: '8px 10px',
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 8,
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 7, minWidth: 0, flex: '1 1 200px' }}>
        <Package size={15} color="#0F766E" style={{ marginTop: 2, flexShrink: 0 }} aria-hidden="true" />
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: 'var(--text-primary)',
              overflowWrap: 'anywhere',
              lineHeight: 1.35,
            }}
          >
            {part.part_name}
          </div>
          <div className="mono-code" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            Mã kho: {part.part_code}
          </div>
        </div>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, flexShrink: 0 }}>
        <span className="tabular-nums" style={{ fontSize: 13, fontWeight: 700, color: '#0F766E' }}>
          {formatVnd(part.unit_price)}
        </span>
        <Tag color={outOfStock ? 'red' : 'green'} style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 600 }}>
          <span className="tabular-nums">
            {outOfStock ? 'Hết hàng trong kho' : `Kho còn ${stock.toLocaleString('vi-VN')}`}
          </span>
        </Tag>
      </div>
    </div>
  );
}

export function InspectionCriteriaList({
  details = [],
  loading = false,
  initialStatusFilter = 'ALL',
}) {
  const [statusFilter, setStatusFilter] = useState(initialStatusFilter);
  const [groupFilter, setGroupFilter] = useState('');
  const [keyword, setKeyword] = useState('');

  const counts = useMemo(() => {
    const summary = {
      ALL: details.length,
      FAIL_REPLACE: 0,
      DEGRADED: 0,
      PASS: 0,
      totalDeducted: 0,
    };
    for (const item of details) {
      if (item.result_status === 'FAIL_REPLACE') summary.FAIL_REPLACE += 1;
      else if (item.result_status === 'DEGRADED') summary.DEGRADED += 1;
      else if (item.result_status === 'PASS') summary.PASS += 1;
      summary.totalDeducted += Number(item.deducted_points || 0);
    }
    return summary;
  }, [details]);

  const groupOptions = useMemo(() => {
    const seen = new Set();
    const list = [];
    for (const item of details) {
      const grp = item.group_name?.trim();
      if (grp && !seen.has(grp)) {
        seen.add(grp);
        list.push({ value: grp, label: grp });
      }
    }
    return list;
  }, [details]);

  const filteredDetails = useMemo(() => {
    const kw = keyword.trim().toLowerCase();
    return details.filter((item) => {
      if (statusFilter !== 'ALL' && item.result_status !== statusFilter) {
        return false;
      }
      if (groupFilter && item.group_name !== groupFilter) {
        return false;
      }
      if (!kw) {
        return true;
      }
      return [
        item.criteria_name,
        item.group_name,
        item.pass_standard,
        item.note,
        item.suggested_part?.part_name,
        item.suggested_part?.part_code,
      ]
        .filter(Boolean)
        .some((text) => String(text).toLowerCase().includes(kw));
    });
  }, [details, groupFilter, keyword, statusFilter]);

  return (
    <section
      aria-label="Chi tiết 25 hạng mục kiểm định kỹ thuật"
      data-testid="inspection-criteria-25-section"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid var(--border-hairline)',
        borderRadius: 12,
        padding: 20,
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
      }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 240px' }}>
          <Typography.Title level={4} style={{ margin: '0 0 4px', fontSize: 16.5, lineHeight: 1.35 }}>
            Chi tiết {details.length || 25} hạng mục kiểm định kỹ thuật
          </Typography.Title>
          <Typography.Text style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
            Đối chiếu kết quả chấm từng hạng mục, ảnh minh chứng lỗi và tồn kho linh kiện đề xuất.
          </Typography.Text>
        </div>

        <Tag color="default" style={{ margin: 0, fontWeight: 600, whiteSpace: 'nowrap' }}>
          <span className="tabular-nums">Tổng điểm trừ: -{counts.totalDeducted} điểm</span>
        </Tag>
      </div>

      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div className="device-status-pills" role="group" aria-label="Lọc hạng mục theo kết quả">
          {STATUS_FILTER_PILLS.map((pill) => {
            const active = statusFilter === pill.key;
            const countVal = counts[pill.key] ?? 0;
            return (
              <button
                key={pill.key}
                type="button"
                className="device-filter-pill"
                aria-pressed={active}
                onClick={() => setStatusFilter(pill.key)}
              >
                <span>{pill.label}</span>
                <span className="tabular-nums" style={{ opacity: active ? 1 : 0.72 }}>
                  ({countVal})
                </span>
              </button>
            );
          })}
        </div>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 8,
              flex: '1 1 240px',
              justifyContent: 'flex-end',
              minWidth: 0,
              maxWidth: '100%',
            }}
          >
            <Select
              allowClear
              placeholder="Nhóm kiểm tra"
              value={groupFilter || undefined}
              onChange={(val) => setGroupFilter(val || '')}
              options={groupOptions}
              style={{ minWidth: 0, flex: '1 1 150px', maxWidth: 200 }}
            />
            <Input
              allowClear
              prefix={<Search size={14} color="#64748B" />}
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="Tìm tên tiêu chí, ghi chú, mã kho..."
              style={{ minWidth: 0, flex: '1 1 190px', maxWidth: 320 }}
            />
          </div>
      </div>

      {loading && details.length === 0 ? (
        <Skeleton active paragraph={{ rows: 7 }} />
      ) : filteredDetails.length === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="Không có hạng mục nào khớp bộ lọc đang chọn."
        />
      ) : (
        <Image.PreviewGroup>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {filteredDetails.map((item, idx) => {
              const orderNo = item.display_order || idx + 1;
              const statusMeta = INSPECTION_RESULT_STATUS_META[item.result_status] || {
                label: item.result_status,
                tagColor: 'default',
              };
              const isFailReplace = item.result_status === 'FAIL_REPLACE';
              const isDegraded = item.result_status === 'DEGRADED';

              return (
                <article
                  key={item.detail_id || `${item.criteria_id}-${orderNo}`}
                  data-testid={`criteria-row-${orderNo}`}
                  style={{
                    border: isFailReplace
                      ? '1px solid #FECACA'
                      : isDegraded
                        ? '1px solid #FED7AA'
                        : '1px solid var(--border-hairline)',
                    backgroundColor: isFailReplace
                      ? '#FFFDFD'
                      : isDegraded
                        ? '#FFFDF9'
                        : '#FFFFFF',
                    borderRadius: 10,
                    padding: '12px 14px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                    minWidth: 0,
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'flex-start',
                      justifyContent: 'space-between',
                      gap: 10,
                    }}
                  >
                    <div style={{ minWidth: 0, flex: '1 1 240px', display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                      <span
                        className="tabular-nums"
                        style={{
                          minWidth: 30,
                          height: 26,
                          paddingInline: 6,
                          borderRadius: 6,
                          backgroundColor: '#F1F5F9',
                          color: 'var(--text-primary)',
                          fontSize: 12.5,
                          fontWeight: 700,
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          flexShrink: 0,
                        }}
                      >
                        #{String(orderNo).padStart(2, '0')}
                      </span>

                      <div style={{ minWidth: 0 }}>
                        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
                          <span
                            style={{
                              fontSize: 14,
                              fontWeight: 600,
                              color: 'var(--text-primary)',
                              overflowWrap: 'anywhere',
                              lineHeight: 1.4,
                            }}
                          >
                            {item.criteria_name}
                          </span>
                          {item.is_critical ? (
                            <Tag
                              color="red"
                              icon={<ShieldAlert size={11} style={{ marginRight: 3, verticalAlign: 'middle' }} />}
                              style={{ margin: 0, whiteSpace: 'nowrap', fontSize: 11.5 }}
                            >
                              Tiêu chí bắt buộc
                            </Tag>
                          ) : null}
                        </div>

                        <div
                          style={{
                            fontSize: 12.5,
                            color: 'var(--text-secondary)',
                            marginTop: 2,
                            overflowWrap: 'anywhere',
                            lineHeight: 1.45,
                          }}
                        >
                          {item.group_name ? <strong>{item.group_name}</strong> : null}
                          {item.group_name && item.pass_standard ? ' · ' : null}
                          {item.pass_standard ? `Chuẩn đạt: ${item.pass_standard}` : null}
                        </div>
                      </div>
                    </div>

                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'center',
                        gap: 6,
                        flexShrink: 0,
                      }}
                    >
                      <Tag color={statusMeta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 600 }}>
                        {statusMeta.label}
                      </Tag>
                      <Tag
                        color={item.deducted_points > 0 ? 'volcano' : 'default'}
                        style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 600 }}
                      >
                        <span className="tabular-nums">
                          {item.deducted_points > 0 ? `-${item.deducted_points} điểm` : '0 điểm'}
                        </span>
                      </Tag>
                    </div>
                  </div>

                  {item.note || item.evidence_image_url ? (
                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'flex-start',
                        justifyContent: 'space-between',
                        gap: 12,
                        paddingTop: 4,
                      }}
                    >
                      <div style={{ minWidth: 0, flex: '1 1 220px' }}>
                        {item.note ? (
                          <div
                            style={{
                              fontSize: 13,
                              color: 'var(--text-secondary)',
                              lineHeight: 1.5,
                              overflowWrap: 'anywhere',
                            }}
                          >
                            <span style={{ fontWeight: 500, color: 'var(--text-primary)' }}>
                              Ghi chú kiểm định:{' '}
                            </span>
                            {item.note}
                          </div>
                        ) : (
                          <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                            Không có ghi chú thêm từ kỹ thuật viên.
                          </span>
                        )}
                      </div>

                      {item.evidence_image_url ? (
                        <DefectEvidenceThumb
                          url={item.evidence_image_url}
                          criteriaName={item.criteria_name}
                        />
                      ) : null}
                    </div>
                  ) : null}

                  {isFailReplace || item.suggested_part ? (
                    <SuggestedPartBadge part={item.suggested_part} />
                  ) : null}
                </article>
              );
            })}
          </div>
        </Image.PreviewGroup>
      )}
    </section>
  );
}
