/**
 * Bộ dữ liệu biên (break-ui) chỉ dùng khi bật ?dev=1 trong môi trường phát triển.
 * Không hiển thị ở bản build production.
 */
export const WORST_CASE_USERS_LIST = [
  {
    user_id: 'usr-worst-01',
    username: 'nguyen.hoang.bao.ngoc.truongca.mienbac.2026',
    full_name:
      'Nguyễn Hoàng Bảo Ngọc Quỳnh Phương Anh — Trưởng ca Tiếp nhận & Hậu mãi Khu vực Miền Bắc',
    role: 'SALESPERSON',
    is_active: true,
    is_root_admin: false,
    created_at: '2026-11-28T09:15:00Z',
  },
  {
    user_id: 'usr-worst-02',
    username: 'an',
    full_name: 'An',
    role: 'TECHNICIAN',
    is_active: false,
    is_root_admin: false,
    created_at: '2026-10-12T14:40:00Z',
  },
  {
    user_id: 'usr-seed-admin-01',
    username: 'admin',
    full_name: 'Quản trị viên Hệ thống',
    role: 'ADMIN',
    is_active: true,
    is_root_admin: true,
    created_at: '2026-09-01T08:00:00Z',
  },
  {
    user_id: 'usr-worst-04',
    username: 'kythuatvien_chuyen_sau_mainboard_ic_nguon_001',
    full_name: 'Trần Quốc Huy (Chuyên sửa Bo mạch & IC Nguồn)',
    role: 'TECHNICIAN',
    is_active: true,
    is_root_admin: false,
    created_at: '2026-12-01T16:25:00Z',
  },
  {
    user_id: 'usr-worst-05',
    username: 'admin_duphong_ca_chieu',
    full_name: 'Phạm Minh Quân',
    role: 'ADMIN',
    is_active: true,
    is_root_admin: false,
    created_at: '2026-12-03T11:05:00Z',
  },
  {
    user_id: 'usr-worst-06',
    username: 'sales_nghi_viec_2025',
    full_name: 'Lê Thị Mai Hương',
    role: 'SALESPERSON',
    is_active: false,
    is_root_admin: false,
    created_at: '2025-12-30T17:59:00Z',
  },
];
