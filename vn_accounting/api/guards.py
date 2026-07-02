# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Guard phân quyền dùng chung cho các endpoint ĐỌC số liệu của SPA /kt.

Các endpoint dashboard/utils chạy raw SQL / frappe.db trực tiếp nên KHÔNG đi qua
role permission + user permission chuẩn của Frappe — mọi user đăng nhập đều gọi
được. Module này bịt lỗ hổng đó ở 2 tầng:

1. ``require_accounting_read()`` — user phải mang ít nhất một role kế toán:
   System Manager / Accounts Manager / Accounts User (role hệ thống + ERPNext)
   hoặc role ``Vietnam *`` của app (setup/roles.py). Sai → PermissionError.
2. ``require_company_access(company)`` — company phải nằm trong danh sách
   ``frappe.get_list("Company", pluck="name")`` của chính user đó (get_list tôn
   trọng cả role permission lẫn User Permission trên Company). Sai → PermissionError.

Phần phân loại role / đối chiếu company là python thuần, unit test KHÔNG cần
site Frappe (vn_accounting/tests/test_api_guards.py) — cùng pattern guard import
frappe như api/ai.py và api/dashboard.py.
"""

try:
	import frappe
	from frappe import _
except ImportError:  # cho phép unit test python thuần, không cần bench/site
	frappe = None

	def _(msg):
		return msg


# ---------------------------------------------------------------------------
# Lõi python thuần (không đụng frappe) — unit test trực tiếp
# ---------------------------------------------------------------------------

#: Role hệ thống / ERPNext được xem số liệu kế toán (ngoài các role Vietnam *).
ACCOUNTING_BASE_ROLES = frozenset(
	{
		"Administrator",
		"System Manager",
		"Accounts Manager",
		"Accounts User",
	}
)

#: Mọi role kế toán VN của app đều bắt đầu bằng tiền tố này (setup/roles.py) —
#: đối chiếu theo tiền tố cùng ngữ nghĩa LIKE 'Vietnam %' của api/permissions.py,
#: nên role Vietnam * do site tự thêm (chỉ System Manager tạo được Role) cũng qua.
VN_ROLE_PREFIX = "Vietnam "


def is_accounting_read_role(role):
	"""Một role có được xem số liệu kế toán không — python thuần.

	True với ACCOUNTING_BASE_ROLES và role bắt đầu bằng "Vietnam " (phải có tên
	sau tiền tố). So khớp CASE-SENSITIVE đúng như tên Role trong Frappe.
	"""
	if not role or not isinstance(role, str):
		return False
	if role in ACCOUNTING_BASE_ROLES:
		return True
	return role.startswith(VN_ROLE_PREFIX) and len(role) > len(VN_ROLE_PREFIX)


def has_accounting_read(roles):
	"""User mang danh sách ``roles`` có được xem số liệu kế toán không.

	Chỉ cần MỘT role hợp lệ; None/rỗng → False.
	"""
	return any(is_accounting_read_role(role) for role in (roles or ()))


def is_company_allowed(company, allowed_companies):
	"""``company`` có nằm trong danh sách company user được phép không.

	company rỗng/None → False (endpoint đọc theo company bắt buộc phải truyền).
	"""
	if not company:
		return False
	return company in (allowed_companies or ())


# ---------------------------------------------------------------------------
# Guard chạy trong bench (cần frappe) — gọi ở đầu mỗi endpoint whitelist
# ---------------------------------------------------------------------------


def get_allowed_companies():
	"""Danh sách Company user hiện tại ĐƯỢC PHÉP đọc.

	frappe.get_list tôn trọng cả role permission lẫn User Permission; user không
	có quyền read Company → coi như không được xem company nào.
	"""
	try:
		return frappe.get_list("Company", pluck="name")
	except frappe.PermissionError:
		return []


def require_company_access(company):
	"""Chặn truy cập chéo company: throw PermissionError nếu ``company`` không
	nằm trong danh sách company user được phép (User Permission)."""
	if not company:
		frappe.throw(_("Thiếu tham số company."))
	if not is_company_allowed(company, get_allowed_companies()):
		frappe.throw(
			_("Bạn không có quyền xem số liệu của công ty {0}.").format(company),
			frappe.PermissionError,
		)


#: Sentinel phân biệt "không truyền company" với company=None/"" từ FE
_COMPANY_UNSET = object()


def require_accounting_read(company=_COMPANY_UNSET):
	"""Guard chuẩn cho endpoint đọc số liệu kế toán — gọi ở dòng đầu endpoint.

	1. User phải mang role kế toán (xem ``is_accounting_read_role``);
	2. Endpoint đọc theo company thì truyền company vào đây: company phải nằm
	   trong danh sách user được phép — xem ``require_company_access``. Truyền
	   None/"" (FE gửi null/bỏ trống) vẫn bị chặn "Thiếu tham số company.";
	   endpoint KHÔNG có tham số company thì gọi không đối số.

	Sai bất kỳ bước nào → frappe.throw PermissionError, message tiếng Việt.
	"""
	if not has_accounting_read(frappe.get_roles()):
		frappe.throw(
			_(
				"Bạn không có quyền xem số liệu kế toán — cần vai trò kế toán"
				" (Vietnam *, Accounts Manager/User hoặc System Manager)."
			),
			frappe.PermissionError,
		)
	if company is not _COMPANY_UNSET:
		require_company_access(company)
