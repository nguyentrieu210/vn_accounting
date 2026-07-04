# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""setup/vietnamize_masters.py — Việt hóa seed data tiếng Anh của ERPNext.

Seed mặc định của ERPNext lộ tên tiếng Anh ra UI SPA: Item Group ("All Item
Groups", "Products"...), Customer/Supplier Group ("Commercial", "Individual",
"Services"...), Territory, UOM ("Nos", "Box"...), Price List ("Standard
Selling"/"Standard Buying"), Warehouse ("Stores - <abbr>"...), Mode of Payment
("Cash", "Wire Transfer"...). vietnamize_all() rename sang tên tiếng Việt
chuẩn danh mục MISA — IDEMPOTENT: chạy lại bao nhiêu lần cũng được (record
đã đổi / không tồn tại / tên mới đã có → skip, không lỗi).

Kỹ thuật (đã tra source ERPNext v16 trong container):
- Item Group / Customer Group / Supplier Group / Territory / UOM / Price List /
  Mode of Payment đều autoname "field:<x>_name" + allow_rename=1 →
  frappe.rename_doc tự cập nhật field autoname (update_autoname_field trong
  frappe/model/rename_doc.py) VÀ mọi Link field trỏ tới (Item.item_group,
  Item.stock_uom, Selling Settings.selling_price_list...).
- Warehouse autoname là code python "<warehouse_name> - <abbr>" (KHÔNG phải
  field:) và json KHÔNG có allow_rename → phải force=True và db_set thêm
  warehouse_name sau khi rename (rename_doc không tự cập nhật field này).
- Từng record bọc savepoint + try/except riêng: 1 record hỏng không chặn cả
  batch, lỗi ghi frappe.log_error và trả về trong summary["failed"].

Đăng ký gọi trong install.ensure_customizations (after_install/after_migrate)
→ site mới cài app là tự có danh mục tiếng Việt.
"""

import frappe

# (doctype, tên seed tiếng Anh, tên tiếng Việt) — CHỈ các record seed sẵn của
# ERPNext; record người dùng tự tạo không nằm trong danh sách nên không bị đụng.
RENAMES = [
	# Nhóm vật tư hàng hóa (Item Group — tree, autoname field:item_group_name)
	("Item Group", "All Item Groups", "Tất cả nhóm hàng"),
	("Item Group", "Products", "Hàng hóa"),
	("Item Group", "Services", "Dịch vụ"),
	("Item Group", "Raw Material", "Nguyên vật liệu"),
	("Item Group", "Sub Assemblies", "Bán thành phẩm"),
	("Item Group", "Consumable", "Vật tư tiêu hao"),
	# Nhóm khách hàng (Customer Group — tree, autoname field:customer_group_name)
	("Customer Group", "All Customer Groups", "Tất cả nhóm khách hàng"),
	("Customer Group", "Commercial", "Doanh nghiệp"),
	("Customer Group", "Individual", "Cá nhân"),
	("Customer Group", "Government", "Nhà nước"),
	("Customer Group", "Non Profit", "Phi lợi nhuận"),
	# Nhóm nhà cung cấp (Supplier Group — tree, autoname field:supplier_group_name)
	("Supplier Group", "All Supplier Groups", "Tất cả nhóm NCC"),
	("Supplier Group", "Services", "Dịch vụ"),
	("Supplier Group", "Local", "Trong nước"),
	("Supplier Group", "Raw Material", "Nguyên vật liệu"),
	("Supplier Group", "Electrical", "Thiết bị điện"),
	("Supplier Group", "Hardware", "Phần cứng"),
	("Supplier Group", "Pharmaceutical", "Dược phẩm"),
	("Supplier Group", "Distributor", "Nhà phân phối"),
	# Địa bàn (Territory — tree, autoname field:territory_name; "Vietnam" giữ nguyên)
	("Territory", "All Territories", "Tất cả địa bàn"),
	("Territory", "Rest Of The World", "Nước ngoài"),
	# Đơn vị tính (UOM — autoname field:uom_name; "Kg" giữ nguyên).
	# CHỈ đổi các UOM seed hay lộ ra UI — UOM seed khác (Pair, Gram...) giữ
	# tên gốc, người dùng đổi tay được vì UOM allow_rename=1.
	("UOM", "Nos", "Cái"),
	("UOM", "Unit", "Đơn vị"),
	("UOM", "Box", "Hộp"),
	("UOM", "Meter", "Mét"),
	("UOM", "Litre", "Lít"),
	("UOM", "Set", "Bộ"),
	("UOM", "Hour", "Giờ"),
	("UOM", "Day", "Ngày"),
	# Bảng giá (Price List — autoname field:price_list_name)
	("Price List", "Standard Selling", "Bảng giá bán chuẩn"),
	("Price List", "Standard Buying", "Bảng giá mua chuẩn"),
	# Hình thức thanh toán (Mode of Payment — autoname field:mode_of_payment)
	("Mode of Payment", "Cash", "Tiền mặt"),
	("Mode of Payment", "Wire Transfer", "Chuyển khoản"),
	("Mode of Payment", "Bank Draft", "Ủy nhiệm chi"),
	("Mode of Payment", "Credit Card", "Thẻ tín dụng"),
	("Mode of Payment", "Cheque", "Séc"),
]

# Warehouse seed theo từng company: tên = "<warehouse_name> - <abbr>".
# (tên gốc tiếng Anh, tên tiếng Việt — rename giữ hậu tố " - <abbr>")
WAREHOUSE_RENAMES = [
	("All Warehouses", "Tất cả kho"),
	("Stores", "Kho hàng"),
	("Work In Progress", "Kho sản xuất dở dang"),
	("Finished Goods", "Kho thành phẩm"),
	("Goods In Transit", "Hàng đang chuyển"),
]


def vietnamize_all():
	"""Việt hóa toàn bộ seed data tiếng Anh. Idempotent — gọi được nhiều lần.

	Trả về summary {"renamed": [...], "skipped": [...], "failed": [...]}
	để bench execute / verify script soi được đã đổi những gì.
	"""
	summary = {"renamed": [], "skipped": [], "failed": []}

	for doctype, old, new in RENAMES:
		_rename_one(doctype, old, new, summary)

	_vietnamize_warehouses(summary)

	frappe.clear_cache()
	return summary


def _rename_one(doctype, old, new, summary, warehouse_base=None):
	"""Rename 1 record, bắt lỗi riêng để không chặn cả batch.

	warehouse_base: riêng Warehouse (autoname python, không phải field:) —
	tên tiếng Việt KHÔNG hậu tố để db_set lại warehouse_name sau khi rename.
	"""
	key = f"{doctype}: {old} -> {new}"
	try:
		if not frappe.db.exists("DocType", doctype):
			summary["skipped"].append(f"{key} (chưa có DocType — cài từng phần)")
			return
		if not frappe.db.exists(doctype, old):
			# Đã đổi từ lần chạy trước / site không seed record này
			summary["skipped"].append(key)
			return
		merge = False
		if frappe.db.exists(doctype, new):
			# Cả tên cũ lẫn tên mới cùng tồn tại (vd demo đã tạo "Cái" trong khi
			# UOM "Nos" vẫn còn) → MERGE record cũ vào record mới để tên tiếng Anh
			# biến mất mà mọi Link trỏ về record Việt hóa.
			merge = True

		# LƯU Ý: gọi thẳng frappe.model.rename_doc.rename_doc — wrapper
		# frappe.rename_doc (v16) KHÔNG nhận ignore_permissions.
		from frappe.model.rename_doc import rename_doc

		frappe.db.savepoint("vietnamize_one")
		try:
			# force=True: Warehouse không có allow_rename trong json; các doctype
			# còn lại allow_rename=1 nên force không đổi hành vi.
			rename_doc(
				doctype=doctype,
				old=old,
				new=new,
				force=True,
				merge=merge,
				ignore_permissions=True,
				show_alert=False,
				rebuild_search=False,
			)
			if warehouse_base:
				# rename_doc chỉ tự cập nhật field autoname dạng "field:" —
				# Warehouse autoname bằng python nên set tay warehouse_name.
				frappe.db.set_value(
					doctype, new, "warehouse_name", warehouse_base, update_modified=False
				)
			summary["renamed"].append(key)
		except Exception:
			frappe.db.rollback(save_point="vietnamize_one")
			raise
	except Exception:
		frappe.log_error(
			title=f"vn_accounting: vietnamize {doctype} {old}",
			message=frappe.get_traceback(),
		)
		summary["failed"].append(key)


def _vietnamize_warehouses(summary):
	"""Rename warehouse seed của TỪNG company, giữ hậu tố ' - <abbr>'."""
	if not frappe.db.exists("DocType", "Warehouse"):
		return
	for company in frappe.get_all("Company", fields=["name", "abbr"], order_by="creation"):
		if not company.abbr:
			continue
		suffix = f" - {company.abbr}"
		for old_base, new_base in WAREHOUSE_RENAMES:
			_rename_one(
				"Warehouse",
				f"{old_base}{suffix}",
				f"{new_base}{suffix}",
				summary,
				warehouse_base=new_base,
			)
