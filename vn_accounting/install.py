"""Thiết lập sau khi cài app / sau mỗi lần migrate.

Mọi hàm ở đây PHẢI idempotent: chạy lại nhiều lần không tạo trùng bản ghi.
"""

import frappe


def after_install():
	ensure_customizations()


def after_migrate():
	ensure_customizations()


def ensure_customizations():
	from vn_accounting.setup.custom_fields import create_all_custom_fields
	from vn_accounting.setup.dimensions import create_accounting_dimensions
	from vn_accounting.setup.roles import create_roles

	create_roles()
	create_all_custom_fields()
	create_accounting_dimensions()

	# Bộ role MISA mở rộng cho màn Quản trị hệ thống (setup/roles_misa.py) —
	# idempotent; import guarded, app cài được từng phần.
	try:
		from vn_accounting.setup.roles_misa import create_misa_roles
	except ImportError:
		pass
	else:
		create_misa_roles()

	# Naming series PT-/PC-/UNC- theo BA 02 (module cash_bank) — import guarded,
	# app cài được từng phần.
	try:
		from vn_accounting.setup.fields_cash_bank import ensure_naming_series
	except ImportError:
		pass
	else:
		ensure_naming_series()

	# 2 template BCTC mặc định B01-DN/B02-DN TT200 (module BCTC) — hàm idempotent,
	# tự return nếu DocType chưa migrate; import guarded, app cài được từng phần.
	try:
		from vn_accounting.vn_accounting.doctype.vietnam_financial_statement_template.vietnam_financial_statement_template import (
			build_default_templates,
		)
	except ImportError:
		pass
	else:
		build_default_templates()

	# Audit trail TT99/2025: bật track_changes qua Property Setter cho các
	# DocType kế toán (module audit_trail) — idempotent; import guarded,
	# app cài được từng phần.
	try:
		from vn_accounting.setup.audit_trail import enable_audit_trail
	except ImportError:
		pass
	else:
		enable_audit_trail()

	# Seed template thuế GTGT 8/10% (VAT input 133 / output 3331) cho company đã
	# áp COA VN (module setup.tax_templates) — idempotent, tự bỏ qua company thiếu
	# TK 3331/133; import guarded, app cài được từng phần.
	try:
		from vn_accounting.setup.tax_templates import ensure_vat_templates
	except ImportError:
		pass
	else:
		ensure_vat_templates()

	# Gắn account_type cho TK 141 (Receivable) / 334 (Payable) để bút toán gắn được
	# đối tượng Nhân viên (tạm ứng / phải trả người lao động) + seed Employee demo.
	# Idempotent; import guarded.
	try:
		from vn_accounting.setup.coa_party_types import ensure_party_account_types, ensure_demo_employees
	except ImportError:
		pass
	else:
		ensure_party_account_types()
		ensure_demo_employees()

	# Việt hóa seed data tiếng Anh của ERPNext (Item Group Products/Services,
	# UOM Nos/Box, Price List Standard Selling/Buying, Warehouse Stores...,
	# Mode of Payment Cash...) sang tên danh mục MISA — idempotent, record đã
	# đổi/không tồn tại thì skip; import guarded, app cài được từng phần.
	try:
		from vn_accounting.setup.vietnamize_masters import vietnamize_all
	except ImportError:
		pass
	else:
		vietnamize_all()

	frappe.clear_cache()
