import math

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password, is_root_admin_user, is_root_admin_username
from app.models import AuditLog, User, UserRole
from app.models.common import generate_uuid_str
from app.repositories import UserRepository
from app.schemas.user import (
    UserCreateRequest,
    UserItemPayload,
    UserListPayload,
    UserUpdateRequest,
)


class UserService:
    """Quản trị tài khoản nhân sự theo Biến thể 1B: 1 Quản trị gốc + Quản trị ủy quyền (BE-030)."""

    @staticmethod
    def _serialize_user(user: User) -> UserItemPayload:
        return UserItemPayload(
            user_id=user.user_id,
            username=user.username,
            full_name=user.full_name,
            role=UserRole(user.role),
            is_active=user.is_active,
            is_root_admin=is_root_admin_user(user),
            created_at=user.created_at,
        )

    @staticmethod
    def _build_user_not_found_error(user_id: str) -> NotFoundError:
        return NotFoundError(
            f"Không tìm thấy tài khoản nhân sự '{user_id}'",
            errors=[
                {
                    "field": "user_id",
                    "message": "Tài khoản nhân sự không tồn tại",
                    "type": "user_not_found",
                }
            ],
        )

    @staticmethod
    def _build_username_duplicate_error(username: str) -> ConflictError:
        return ConflictError(
            f"Tên đăng nhập '{username}' đã tồn tại trong hệ thống",
            errors=[
                {
                    "field": "username",
                    "message": "Tên đăng nhập bị trùng lặp trong bảng users",
                    "type": "username_duplicate",
                }
            ],
        )

    @staticmethod
    def _is_username_integrity_error(exc: IntegrityError) -> bool:
        orig = exc.orig
        diag = getattr(orig, "diag", None)
        constraint_name = str(getattr(diag, "constraint_name", None) or "").lower()
        error_text = str(orig or exc).lower()
        combined = f"{constraint_name} {error_text}"
        return "username" in combined or "users_username_key" in combined

    @classmethod
    def list_users(
        cls,
        session: Session,
        *,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> UserListPayload:
        """Liệt kê tài khoản nhân sự có phân trang, bộ lọc và số đếm tổng quan."""
        users, total = UserRepository.list_users(
            session,
            role=role,
            is_active=is_active,
            search=search,
            page=page,
            page_size=page_size,
        )
        all_total, active_count, inactive_count, role_counts = UserRepository.get_summary_counts(
            session
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return UserListPayload(
            items=[cls._serialize_user(user) for user in users],
            total=total,
            all_total=all_total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            active_count=active_count,
            inactive_count=inactive_count,
            role_counts=role_counts,
        )

    @classmethod
    def get_user_detail(cls, session: Session, *, user_id: str) -> UserItemPayload:
        """Trả về chi tiết một tài khoản nhân sự theo user_id."""
        user = UserRepository.get_by_id(session, user_id)
        if user is None:
            raise cls._build_user_not_found_error(user_id)
        return cls._serialize_user(user)

    @classmethod
    def create_user(
        cls,
        session: Session,
        *,
        payload: UserCreateRequest,
        actor: User,
    ) -> UserItemPayload:
        """Tạo tài khoản nhân sự mới với mật khẩu băm bcrypt và ghi AuditLog."""
        actor_is_root = is_root_admin_user(actor)
        if payload.role == UserRole.ADMIN and not actor_is_root:
            raise ForbiddenError(
                "Chỉ tài khoản Quản trị gốc mới có quyền tạo thêm tài khoản Quản trị viên",
                errors=[
                    {
                        "field": "role",
                        "message": "Quản trị ủy quyền chỉ được tạo Kinh doanh hoặc Kỹ thuật viên",
                        "type": "root_admin_required",
                    }
                ],
            )
        if is_root_admin_username(payload.username) and not actor_is_root:
            raise ForbiddenError(
                "Tên đăng nhập này được dành riêng cho tài khoản Quản trị gốc",
                errors=[
                    {
                        "field": "username",
                        "message": "Không được phép tạo tài khoản trùng danh tính Quản trị gốc",
                        "type": "root_admin_protected",
                    }
                ],
            )

        existing = UserRepository.get_by_username_case_insensitive(session, payload.username)
        if existing is not None:
            raise cls._build_username_duplicate_error(payload.username)

        user_id = generate_uuid_str()
        new_user = User(
            user_id=user_id,
            username=payload.username,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=payload.role.value,
            is_active=payload.is_active,
        )
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="USER_CREATE",
            entity_name="users",
            entity_id=user_id,
            payload_json={
                "username": new_user.username,
                "full_name": new_user.full_name,
                "role": new_user.role,
                "is_active": new_user.is_active,
                "actor_is_root_admin": actor_is_root,
                "target_is_root_admin": is_root_admin_user(new_user),
            },
        )

        try:
            with session.begin_nested():
                UserRepository.add_user(session, new_user)
                session.flush()
                UserRepository.add_audit_log(session, audit_log)
                session.flush()
        except IntegrityError as exc:
            session.rollback()
            if cls._is_username_integrity_error(exc):
                raise cls._build_username_duplicate_error(payload.username) from exc
            raise

        session.commit()
        created = UserRepository.get_by_id(session, user_id)
        assert created is not None
        return cls._serialize_user(created)

    @classmethod
    def update_user(
        cls,
        session: Session,
        *,
        user_id: str,
        payload: UserUpdateRequest,
        actor: User,
    ) -> UserItemPayload:
        """Cập nhật thông tin/vai trò/trạng thái/mật khẩu nhân sự & ghi AuditLog."""
        target = UserRepository.get_by_id_for_update(session, user_id)
        if target is None:
            session.rollback()
            raise cls._build_user_not_found_error(user_id)

        actor_is_root = is_root_admin_user(actor)
        target_is_root = is_root_admin_user(target)
        is_self = target.user_id == actor.user_id

        # 1. Bảo vệ tuyệt đối tài khoản Quản trị gốc trước mọi tài khoản khác
        if target_is_root and not is_self:
            session.rollback()
            raise ForbiddenError(
                "Không thể chỉnh sửa, đặt lại mật khẩu hoặc khóa tài khoản Quản trị gốc",
                errors=[
                    {
                        "field": "user_id",
                        "message": "Tài khoản Quản trị gốc được bảo vệ tuyệt đối",
                        "type": "root_admin_protected",
                    }
                ],
            )

        # 2. Quản trị ủy quyền không được tác động tới Quản trị viên khác hoặc nâng quyền lên ADMIN
        if not actor_is_root:
            if not is_self and target.role == UserRole.ADMIN.value:
                session.rollback()
                raise ForbiddenError(
                    "Chỉ tài khoản Quản trị gốc mới có quyền chỉnh sửa hoặc khóa "
                    "Quản trị viên khác",
                    errors=[
                        {
                            "field": "user_id",
                            "message": (
                                "Quản trị ủy quyền không thể tác động tới Quản trị viên khác"
                            ),
                            "type": "cannot_manage_peer_admin",
                        }
                    ],
                )
            if payload.role == UserRole.ADMIN and target.role != UserRole.ADMIN.value:
                session.rollback()
                raise ForbiddenError(
                    "Chỉ tài khoản Quản trị gốc mới có quyền nâng vai trò lên Quản trị viên",
                    errors=[
                        {
                            "field": "role",
                            "message": (
                                "Quản trị ủy quyền chỉ được phân quyền Kinh doanh hoặc "
                                "Kỹ thuật viên"
                            ),
                            "type": "root_admin_required",
                        }
                    ],
                )

        # 3. Bảo vệ không tự khóa hoặc tự hạ vai trò tài khoản đang đăng nhập
        if is_self:
            if payload.is_active is False:
                session.rollback()
                raise ConflictError(
                    "Không thể tự khóa tài khoản quản trị đang đăng nhập",
                    errors=[
                        {
                            "field": "is_active",
                            "message": "Quản trị viên không thể tự vô hiệu hóa chính mình",
                            "type": "cannot_deactivate_self",
                        }
                    ],
                )
            if payload.role is not None and payload.role.value != UserRole.ADMIN.value:
                session.rollback()
                raise ConflictError(
                    "Không thể tự hạ vai trò quản trị của chính mình",
                    errors=[
                        {
                            "field": "role",
                            "message": "Quản trị viên không thể tự đổi vai trò khỏi quản trị",
                            "type": "cannot_demote_self",
                        }
                    ],
                )

        # 4. Bảo vệ luôn còn ít nhất 1 Quản trị viên đang hoạt động trong hệ thống
        target_next_role = payload.role.value if payload.role is not None else target.role
        target_next_active = (
            payload.is_active if payload.is_active is not None else target.is_active
        )
        loses_admin_privilege = (
            target.role == UserRole.ADMIN.value
            and target.is_active is True
            and (target_next_role != UserRole.ADMIN.value or target_next_active is False)
        )
        if loses_admin_privilege and UserRepository.count_active_admins(session) <= 1:
            session.rollback()
            conflict_field = (
                "role" if target_next_role != UserRole.ADMIN.value else "is_active"
            )
            raise ConflictError(
                "Hệ thống phải duy trì ít nhất một tài khoản quản trị đang hoạt động",
                errors=[
                    {
                        "field": conflict_field,
                        "message": "Không thể khóa hoặc hạ quyền quản trị viên hoạt động cuối cùng",
                        "type": "last_active_admin_protected",
                    }
                ],
            )

        before_snapshot = {
            "full_name": target.full_name,
            "role": target.role,
            "is_active": target.is_active,
        }

        profile_or_role_changed = False
        if payload.full_name is not None and payload.full_name != target.full_name:
            target.full_name = payload.full_name
            profile_or_role_changed = True
        if payload.role is not None and payload.role.value != target.role:
            target.role = payload.role.value
            profile_or_role_changed = True
        if payload.is_active is not None:
            target.is_active = payload.is_active
        if payload.new_password is not None:
            target.password_hash = hash_password(payload.new_password)
            profile_or_role_changed = True

        after_snapshot = {
            "full_name": target.full_name,
            "role": target.role,
            "is_active": target.is_active,
        }

        status_changed = before_snapshot["is_active"] != after_snapshot["is_active"]
        if status_changed and not profile_or_role_changed:
            audit_action = "USER_DEACTIVATE" if not target.is_active else "USER_ACTIVATE"
        else:
            audit_action = "USER_UPDATE"

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action=audit_action,
            entity_name="users",
            entity_id=target.user_id,
            payload_json={
                "username": target.username,
                "before": before_snapshot,
                "after": after_snapshot,
                "password_reset": payload.new_password is not None,
                "actor_is_root_admin": actor_is_root,
                "target_is_root_admin": target_is_root,
            },
        )

        UserRepository.add_audit_log(session, audit_log)
        session.commit()
        session.expire_all()
        updated = UserRepository.get_by_id(session, user_id)
        assert updated is not None
        return cls._serialize_user(updated)
