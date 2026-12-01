export const WEB_ALLOWED_ROLES = ['ADMIN', 'SALESPERSON'];

export const ROLE_META = {
  ADMIN: {
    label: 'Quản trị viên (Admin)',
    shortLabel: 'ADMIN',
    badgeColor: '#0F766E',
    tagColor: 'cyan',
    scopeSummary: 'Toàn quyền vận hành, kho linh kiện, phê duyệt xuất kho, khóa bất biến và quản trị hệ thống.',
  },
  SALESPERSON: {
    label: 'Nhân viên Kinh doanh',
    shortLabel: 'SALESPERSON',
    badgeColor: '#0284C7',
    tagColor: 'blue',
    scopeSummary: 'Tiếp nhận thiết bị BM-01, thỏa thuận giá với khách, in tem QR, bán lẻ và tiếp nhận bảo hành.',
  },
  TECHNICIAN: {
    label: 'Kỹ thuật viên',
    shortLabel: 'TECHNICIAN',
    badgeColor: '#B45309',
    tagColor: 'orange',
    scopeSummary: 'Chỉ sử dụng ứng dụng Android chuyên dụng (kiểm định BM-02, AI chẩn đoán, sửa chữa).',
  },
};

/**
 * Danh mục điều hướng khu quản trị theo phân quyền RBAC (WEB-004 & WEB-005).
 * Nhân sự vai trò SALESPERSON sẽ không thấy các mục chỉ dành riêng cho ADMIN.
 */
export const ADMIN_NAV_ITEMS = [
  {
    key: '/admin',
    path: '/admin',
    label: 'Tổng quan làm việc',
    iconName: 'LayoutDashboard',
    roles: ['ADMIN', 'SALESPERSON'],
    taskRef: 'WEB-004 / WEB-005',
    phaseStatus: 'Đã kích hoạt',
    description: 'Kiểm tra phiên đăng nhập RBAC, trạng thái kết nối API và lối tắt theo vai trò.',
  },
  {
    key: '/admin/dashboard',
    path: '/admin/dashboard',
    label: 'Thống kê KPI',
    iconName: 'BarChart3',
    roles: ['ADMIN'],
    taskRef: 'WEB-020',
    phaseStatus: 'Kế hoạch Tuần 8',
    description: 'Biểu đồ 9 trạng thái vòng đời, tỷ lệ lỗi 7 nhóm và cảnh báo tồn kho thấp.',
  },
  {
    key: '/admin/intake',
    path: '/admin/intake',
    label: 'Tiếp nhận BM-01',
    iconName: 'ScanBarcode',
    roles: ['SALESPERSON', 'ADMIN'],
    taskRef: 'WEB-006 / WEB-007',
    phaseStatus: 'Kế hoạch Tuần 4',
    description: 'Quét IMEI USB Barcode, kiểm tra trùng BR-01 và tải đủ 4 ảnh góc.',
  },
  {
    key: '/admin/devices',
    path: '/admin/devices',
    label: 'Quản lý Thiết bị',
    iconName: 'Smartphone',
    roles: ['ADMIN', 'SALESPERSON'],
    taskRef: 'WEB-008 / WEB-010 / WEB-014',
    phaseStatus: 'Kế hoạch Tuần 4–7',
    description: 'Danh sách 9 trạng thái vòng đời, Cổng 2 thỏa thuận giá, in tem QR và dán nhãn bán.',
  },
  {
    key: '/admin/approvals',
    path: '/admin/approvals',
    label: 'Duyệt & Khóa phiếu',
    iconName: 'ShieldCheck',
    roles: ['ADMIN'],
    taskRef: 'WEB-012 / WEB-013',
    phaseStatus: 'Kế hoạch Tuần 6',
    description: 'Chi tiết 25 hạng mục BM-02, duyệt xuất kho Cổng 3 và khóa bất biến BR-04.',
  },
  {
    key: '/admin/parts',
    path: '/admin/parts',
    label: 'Kho linh kiện',
    iconName: 'PackageCheck',
    roles: ['ADMIN'],
    taskRef: 'WEB-011',
    phaseStatus: 'Kế hoạch Tuần 5',
    description: 'Quản lý tồn kho linh kiện, gán tương thích dòng máy và tra cứu lịch sử thay thế.',
  },
  {
    key: '/admin/sales',
    path: '/admin/sales',
    label: 'Bán lẻ & Hóa đơn',
    iconName: 'ReceiptText',
    roles: ['SALESPERSON', 'ADMIN'],
    taskRef: 'WEB-016',
    phaseStatus: 'Kế hoạch Tuần 7',
    description: 'Lập hóa đơn bán lẻ thiết bị READY_FOR_SALE và kích hoạt bảo hành theo hạng A/B/C.',
  },
  {
    key: '/admin/warranties',
    path: '/admin/warranties',
    label: 'Bảo hành điện tử',
    iconName: 'Wrench',
    roles: ['SALESPERSON', 'ADMIN'],
    taskRef: 'WEB-017 / WEB-018',
    phaseStatus: 'Kế hoạch Tuần 7',
    description: 'Tra cứu hạn bảo hành theo IMEI/QR, tạo phiếu và theo dõi sửa chữa bảo hành.',
  },
  {
    key: '/admin/users',
    path: '/admin/users',
    label: 'Nhân sự & Quyền',
    iconName: 'Users',
    roles: ['ADMIN'],
    taskRef: 'WEB-019',
    phaseStatus: 'Kế hoạch Tuần 8',
    description: 'Quản lý tài khoản nhân sự, phân quyền RBAC và khóa/mở khóa người dùng.',
  },
  {
    key: '/admin/audit-logs',
    path: '/admin/audit-logs',
    label: 'Nhật ký Audit & Danh mục',
    iconName: 'FileClock',
    roles: ['ADMIN'],
    taskRef: 'WEB-021',
    phaseStatus: 'Kế hoạch Tuần 8',
    description: 'Tra cứu nhật ký đối soát trách nhiệm, cấu hình dòng máy và khung điểm BM-02.',
  },
];

export function getAccessibleNavItems(role) {
  return ADMIN_NAV_ITEMS.filter((item) => item.roles.includes(role));
}

export function findNavItemByPath(pathname) {
  return ADMIN_NAV_ITEMS.find((item) => item.path === pathname) || null;
}
