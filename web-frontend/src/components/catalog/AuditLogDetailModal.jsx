import { Button, Empty, Modal, Tag, Typography } from 'antd';

import { formatDateTimeVi } from '../../constants/deviceMeta';
import { ROLE_META } from '../../constants/navigation';
import {
  buildAuditDetailRows,
  getAuditActionMeta,
  getAuditEntityLabel,
} from './auditHumanizer';

const { Text } = Typography;

export function AuditLogDetailModal({ open, item, onCancel }) {
  if (!item) {
    return null;
  }

  const actionMeta = getAuditActionMeta(item.action);
  const entityLabel = getAuditEntityLabel(item.entity_name);
  const roleMeta = ROLE_META[item.actor_role] || { label: 'Nhân sự', tagColor: 'default' };
  const detailRows = buildAuditDetailRows(item.payload_json);

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      title="Chi tiết bản ghi nhật ký"
      width={620}
      destroyOnHidden
      footer={
        <div className="catalog-modal-footer">
          <Button type="primary" onClick={onCancel} style={{ minHeight: 40 }}>
            Đóng
          </Button>
        </div>
      }
    >
      <div className="audit-detail-meta-grid">
        <div className="audit-detail-meta-item">
          <span className="audit-detail-meta-label">Thao tác</span>
          <span
            className="status-pill status-pill--sm"
            style={{
              backgroundColor: actionMeta.bg,
              borderColor: actionMeta.border,
              color: actionMeta.text,
            }}
          >
            {actionMeta.label}
          </span>
        </div>

        <div className="audit-detail-meta-item">
          <span className="audit-detail-meta-label">Phạm vi dữ liệu</span>
          <Text strong>{entityLabel}</Text>
        </div>

        <div className="audit-detail-meta-item">
          <span className="audit-detail-meta-label">Nhân sự thực hiện</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <Text strong>{item.actor_full_name}</Text>
            <Text type="secondary" className="mono-code" style={{ fontSize: 12.5 }}>
              @{item.actor_username}
            </Text>
            <Tag color={roleMeta.tagColor} style={{ margin: 0 }}>
              {roleMeta.label}
            </Tag>
          </div>
        </div>

        <div className="audit-detail-meta-item">
          <span className="audit-detail-meta-label">Thời điểm ghi nhận</span>
          <Text className="tabular-nums">{formatDateTimeVi(item.created_at)}</Text>
        </div>
      </div>

      <div className="audit-detail-changes-section">
        <Text strong style={{ display: 'block', marginBottom: 10 }}>
          Nội dung thay đổi ghi nhận
        </Text>

        {detailRows.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="Không có chi tiết thay đổi bổ sung cho thao tác này."
          />
        ) : (
          <div className="audit-detail-rows">
            {detailRows.map((row) => (
              <div key={row.key} className="audit-detail-row">
                <div className="audit-detail-row-label">{row.label}</div>
                <div className="audit-detail-row-value">
                  {row.isDiff ? (
                    <div className="audit-diff-pair">
                      <span className="audit-diff-before">{row.before}</span>
                      <span className="audit-diff-arrow" aria-hidden="true">
                        →
                      </span>
                      <span className="audit-diff-after">{row.after}</span>
                    </div>
                  ) : (
                    <span>{row.value}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Modal>
  );
}
