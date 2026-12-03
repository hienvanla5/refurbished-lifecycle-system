export const WEB_ALLOWED_ROLES = ['ADMIN', 'SALESPERSON'];

export const ROLE_META = {
  ADMIN: {
    label: 'Quản trị viên',
    shortLabel: 'Quản trị',
    badgeColor: '#0F766E',
    tagColor: 'cyan',
    scopeSummary: 'Toàn quyền tiếp nhận máy, duyệt xuất kho, chốt giá bán, quản lý linh kiện và nhân sự.',
  },
  SALESPERSON: {
    label: 'Nhân viên kinh doanh',
    shortLabel: 'Kinh doanh',
    badgeColor: '#0284C7',
    tagColor: 'blue',
    scopeSummary: 'Tiếp nhận máy thu mua, thỏa thuận giá với khách, in tem QR, bán lẻ và tiếp nhận bảo hành.',
  },
  TECHNICIAN: {
    label: 'Kỹ thuật viên',
    shortLabel: 'Kỹ thuật',
    badgeColor: '#B45309',
    tagColor: 'orange',
    scopeSummary: 'Thao tác kiểm định, thay linh kiện và sửa chữa trên ứng dụng Android chuyên dụng.',
  },
};

/**
 * Danh mục điều hướng khu quản trị theo phân quyền.
 */
export const ADMIN_NAV_ITEMS = [
  {
    key: '/admin',
    path: '/admin',
    label: 'Tổng quan làm việc',
    iconName: 'LayoutDashboard',
    roles: ['ADMIN', 'SALESPERSON'],
    phaseStatus: 'Sẵn sàng',
    description: 'Kiểm tra kết nối hệ thống và mở nhanh các chức năng được cấp quyền.',
  },
  {
    key: '/admin/dashboard',
    path: '/admin/dashboard',
    label: 'Thống kê vận hành',
    iconName: 'BarChart3',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Xem doanh thu, tỷ lệ lỗi thường gặp và cảnh báo linh kiện sắp hết.',
  },
  {
    key: '/admin/intake',
    path: '/admin/intake',
    label: 'Tiếp nhận thiết bị',
    iconName: 'ScanBarcode',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Sẵn sàng',
    description: 'Quét IMEI, chọn dòng máy và lập phiếu thu mua thiết bị.',
  },
  {
    key: '/admin/devices',
    path: '/admin/devices',
    label: 'Quản lý thiết bị',
    iconName: 'Smartphone',
    roles: ['ADMIN', 'SALESPERSON'],
    phaseStatus: 'Sẵn sàng',
    description: 'Lọc 9 trạng thái vòng đời, xem ảnh 4 góc, dòng thời gian và thông tin đã ẩn bớt.',
  },
  {
    key: '/admin/approvals',
    path: '/admin/approvals',
    label: 'Duyệt kho & Chốt giá',
    iconName: 'ShieldCheck',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Xem chi tiết kiểm định, duyệt xuất linh kiện và khóa hồ sơ trước khi bán.',
  },
  {
    key: '/admin/parts',
    path: '/admin/parts',
    label: 'Kho linh kiện',
    iconName: 'PackageCheck',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Quản lý tồn kho, gán dòng máy tương thích và tra lịch sử thay thế.',
  },
  {
    key: '/admin/sales',
    path: '/admin/sales',
    label: 'Bán lẻ & Hóa đơn',
    iconName: 'ReceiptText',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Lập hóa đơn bán lẻ thiết bị đã hoàn tất kiểm định và kích hoạt bảo hành.',
  },
  {
    key: '/admin/warranties',
    path: '/admin/warranties',
    label: 'Bảo hành điện tử',
    iconName: 'Wrench',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tra cứu hạn bảo hành theo IMEI hoặc QR, lập phiếu và theo dõi sửa chữa.',
  },
  {
    key: '/admin/users',
    path: '/admin/users',
    label: 'Nhân sự & Phân quyền',
    iconName: 'Users',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tạo tài khoản, phân vai trò làm việc và khóa tài khoản khi ngừng công tác.',
  },
  {
    key: '/admin/audit-logs',
    path: '/admin/audit-logs',
    label: 'Nhật ký hệ thống & Danh mục',
    iconName: 'FileClock',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tra cứu lịch sử thao tác, cập nhật bảng giá dòng máy và danh mục kiểm định.',
  },
];

export function getAccessibleNavItems(role) {
  return ADMIN_NAV_ITEMS.filter((item) => item.roles.includes(role));
}

export function findNavItemByPath(pathname) {
  return (
    ADMIN_NAV_ITEMS.find(
      (item) =>
        pathname === item.path ||
        (item.path !== '/admin' && pathname.startsWith(`${item.path}/`)),
    ) || null
  );
}
