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

export const NAV_GROUPS = [
  { key: 'operations', label: 'Vận hành' },
  { key: 'commerce', label: 'Kinh doanh & Kho' },
  { key: 'governance', label: 'Quản trị' },
];

/**
 * Danh mục điều hướng khu quản trị chia 3 nhóm theo phân quyền.
 */
export const ADMIN_NAV_ITEMS = [
  {
    key: '/admin',
    path: '/admin',
    groupKey: 'operations',
    groupLabel: 'Vận hành',
    label: 'Tổng quan làm việc',
    iconName: 'LayoutDashboard',
    roles: ['ADMIN', 'SALESPERSON'],
    phaseStatus: 'Sẵn sàng',
    description: 'Kiểm tra kết nối hệ thống và mở nhanh các chức năng được cấp quyền.',
  },
  {
    key: '/admin/intake',
    path: '/admin/intake',
    groupKey: 'operations',
    groupLabel: 'Vận hành',
    label: 'Tiếp nhận thiết bị',
    iconName: 'ScanBarcode',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Sẵn sàng',
    description: 'Quét IMEI, chọn dòng máy và lập phiếu thu mua thiết bị.',
  },
  {
    key: '/admin/devices',
    path: '/admin/devices',
    groupKey: 'operations',
    groupLabel: 'Vận hành',
    label: 'Quản lý thiết bị',
    iconName: 'Smartphone',
    roles: ['ADMIN', 'SALESPERSON'],
    phaseStatus: 'Sẵn sàng',
    description: 'Lọc theo giai đoạn vòng đời, xem ảnh 4 góc, dòng thời gian và in tem QR.',
  },
  {
    key: '/admin/approvals',
    path: '/admin/approvals',
    groupKey: 'operations',
    groupLabel: 'Vận hành',
    label: 'Duyệt kho & Chốt giá',
    iconName: 'ShieldCheck',
    roles: ['ADMIN'],
    phaseStatus: 'Sẵn sàng',
    description: 'Xem đủ 25 hạng mục kiểm định, duyệt xuất linh kiện, chốt giá bán lẻ và khóa hồ sơ.',
  },
  {
    key: '/admin/parts',
    path: '/admin/parts',
    groupKey: 'commerce',
    groupLabel: 'Kinh doanh & Kho',
    label: 'Kho linh kiện',
    iconName: 'PackageCheck',
    roles: ['ADMIN'],
    phaseStatus: 'Sẵn sàng',
    description: 'Quản lý tồn kho, gán dòng máy tương thích và tra lịch sử thay thế.',
  },
  {
    key: '/admin/sales',
    path: '/admin/sales',
    groupKey: 'commerce',
    groupLabel: 'Kinh doanh & Kho',
    label: 'Bán lẻ & Hóa đơn',
    iconName: 'ReceiptText',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Lập hóa đơn bán lẻ thiết bị đã hoàn tất kiểm định và kích hoạt bảo hành.',
  },
  {
    key: '/admin/warranties',
    path: '/admin/warranties',
    groupKey: 'commerce',
    groupLabel: 'Kinh doanh & Kho',
    label: 'Bảo hành điện tử',
    iconName: 'Wrench',
    roles: ['SALESPERSON', 'ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tra cứu hạn bảo hành theo IMEI hoặc QR, lập phiếu và theo dõi sửa chữa.',
  },
  {
    key: '/admin/dashboard',
    path: '/admin/dashboard',
    groupKey: 'governance',
    groupLabel: 'Quản trị',
    label: 'Thống kê vận hành',
    iconName: 'BarChart3',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Xem doanh thu, tỷ lệ lỗi thường gặp và cảnh báo linh kiện sắp hết.',
  },
  {
    key: '/admin/users',
    path: '/admin/users',
    groupKey: 'governance',
    groupLabel: 'Quản trị',
    label: 'Nhân sự & Phân quyền',
    iconName: 'Users',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tạo tài khoản, phân vai trò làm việc và khóa tài khoản khi ngừng công tác.',
  },
  {
    key: '/admin/audit-logs',
    path: '/admin/audit-logs',
    groupKey: 'governance',
    groupLabel: 'Quản trị',
    label: 'Nhật ký & Danh mục',
    iconName: 'FileClock',
    roles: ['ADMIN'],
    phaseStatus: 'Đang phát triển',
    description: 'Tra cứu lịch sử thao tác, cập nhật bảng giá dòng máy và danh mục kiểm định.',
  },
];

export function getAccessibleNavItems(role) {
  return ADMIN_NAV_ITEMS.filter((item) => item.roles.includes(role));
}

export function getGroupedNavItems(role) {
  const accessible = getAccessibleNavItems(role);
  return NAV_GROUPS.map((group) => ({
    ...group,
    items: accessible.filter((item) => item.groupKey === group.key),
  })).filter((group) => group.items.length > 0);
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

export function getBreadcrumbsByPath(pathname, dynamicLabel) {
  const activeItem = findNavItemByPath(pathname);
  if (!activeItem) {
    return [{ title: 'Không gian quản trị' }];
  }

  const isDetailSubroute =
    activeItem.path !== '/admin' &&
    pathname.startsWith(`${activeItem.path}/`) &&
    pathname.length > activeItem.path.length + 1;

  if (isDetailSubroute) {
    return [
      { title: activeItem.label, to: activeItem.path },
      { title: dynamicLabel || 'Chi tiết hồ sơ', isCode: Boolean(dynamicLabel) },
    ];
  }

  return [
    { title: activeItem.groupLabel || 'Quản trị' },
    { title: activeItem.label },
  ];
}
