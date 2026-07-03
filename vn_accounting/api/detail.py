# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API đọc CHI TIẾT 1 chứng từ cho side-panel của SPA /kt.

Màn 19 "Module nghiệp vụ" (kt/module/*) list bản ghi thật; click 1 dòng mở
side-panel chi tiết. Frappe v16 chặn chọn nhiều field nghiệp vụ qua API list /
/api/resource (frappe.client.get cũng đi qua field permission) — nên FE KHÔNG đọc
trực tiếp được full doc. Endpoint này chạy server-side (code app tin cậy) để trả
đủ field, có guard 2 tầng như print.py / misc.py:

- require_accounting_read(): user phải mang role kế toán;
- has_permission(doctype, "read", doc): đúng chứng từ đó phải được phép đọc (tôn
  trọng cả role permission lẫn User Permission trên chứng từ).

Chỉ ĐỌC — không ghi gì vào DB.
"""

import frappe
from frappe import _

from vn_accounting.api.guards import require_accounting_read

#: Trần số dòng bảng con trả về mỗi bảng — chặn payload quá nặng khi doc có
#: hàng trăm dòng con (vd Journal Entry / Stock Entry lớn). FE chỉ hiển thị gọn.
_MAX_CHILD_ROWS = 100

#: DocType được phép mở chi tiết qua endpoint này — đúng các doctype mà màn Module
#: (kho/CCDC/TSCĐ + payroll/costing sắp có) list ra, cộng chứng từ liên quan hay
#: được điều hướng tới (Journal Entry / Payment Entry). Chặn dò doctype tùy ý.
_ALLOWED_DOCTYPES = frozenset(
	{
		"Stock Entry",
		"Stock Reconciliation",
		"Asset",
		"Vietnam Tool and Supplies",
		"Journal Entry",
		"Payment Entry",
		"Budget",
		"Vietnam Salary Sheet",
		"Vietnam Costing Period",
		"Sales Invoice",
		"Purchase Invoice",
	}
)

#: Field kỹ thuật/nội bộ luôn bỏ khỏi payload chi tiết (FE không cần, tránh lộ).
_HIDDEN_FIELDS = frozenset(
	{
		"doctype",
		"idx",
		"owner",
		"parent",
		"parentfield",
		"parenttype",
		"_user_tags",
		"_comments",
		"_assign",
		"_liked_by",
		"_seen",
		"amended_from",
		"naming_series",
	}
)


def _clean_value(v):
	"""Coi 1 giá trị là "rỗng" (bỏ khỏi payload) hay không.

	Bỏ None / chuỗi rỗng / 0 với field số bị coi là rỗng? — KHÔNG bỏ 0 vì nhiều
	field tiền/số 0 vẫn có nghĩa. Chỉ bỏ None và chuỗi rỗng/whitespace, và list rỗng.
	"""
	if v is None:
		return True
	if isinstance(v, str) and not v.strip():
		return True
	if isinstance(v, (list, tuple)) and not v:
		return True
	return False


def _table_fieldnames(meta):
	"""Tên các field bảng con (Table / Table MultiSelect) của 1 doctype."""
	names = set()
	for df in meta.fields:
		if df.fieldtype in ("Table", "Table MultiSelect"):
			names.add(df.fieldname)
	return names


@frappe.whitelist()
def get_doc_detail(doctype, name):
	"""Trả chi tiết 1 chứng từ để FE dựng side-panel (chỉ đọc).

	Tham số:
	- doctype: DocType chứng từ (phải nằm trong _ALLOWED_DOCTYPES);
	- name: mã chứng từ.

	Trả về dict:
	- doctype, name, docstatus, title (title_field nếu có, else name);
	- fields: list [{fieldname, label, fieldtype, value}] các field CHÍNH không rỗng
	  (bỏ field ẩn/bảng con), theo đúng thứ tự khai báo trong DocType — FE tự chọn
	  hiển thị field nào theo doctype;
	- tables: dict {fieldname: {label, columns:[{fieldname,label,fieldtype}], rows:[{...}]}}
	  cho các bảng con (items/accounts...), tối đa _MAX_CHILD_ROWS dòng mỗi bảng.

	Guard: require_accounting_read() + has_permission read trên chính chứng từ.
	"""
	require_accounting_read()

	if not doctype:
		frappe.throw(_("Thiếu tham số doctype."))
	if doctype not in _ALLOWED_DOCTYPES:
		frappe.throw(
			_("Không hỗ trợ mở chi tiết cho loại chứng từ {0}.").format(doctype)
		)
	if not name:
		frappe.throw(_("Thiếu tham số name."))
	if not frappe.db.exists(doctype, name):
		frappe.throw(_("Chứng từ {0} {1} không tồn tại.").format(doctype, name))

	# has_permission tôn trọng role permission + User Permission trên chứng từ
	if not frappe.has_permission(doctype, "read", doc=name):
		frappe.throw(
			_("Bạn không có quyền xem chứng từ {0}.").format(name),
			frappe.PermissionError,
		)

	doc = frappe.get_doc(doctype, name)
	meta = frappe.get_meta(doctype)
	table_fields = _table_fieldnames(meta)

	# Nhãn field (label) tra từ meta để hiển thị tiếng bản địa của Frappe.
	label_by_field = {}
	fieldtype_by_field = {}
	order = []
	for df in meta.fields:
		label_by_field[df.fieldname] = df.label or df.fieldname
		fieldtype_by_field[df.fieldname] = df.fieldtype
		order.append(df.fieldname)

	as_dict = doc.as_dict()

	# --- Field chính (không phải bảng con, không ẩn, không rỗng) theo thứ tự meta ---
	fields = []
	seen = set()

	def _emit(fieldname):
		if fieldname in seen:
			return
		seen.add(fieldname)
		if fieldname in _HIDDEN_FIELDS or fieldname in table_fields:
			return
		# Bỏ các field layout không có dữ liệu
		ft = fieldtype_by_field.get(fieldname)
		if ft in ("Section Break", "Column Break", "Tab Break", "HTML", "Button"):
			return
		value = as_dict.get(fieldname)
		if _clean_value(value):
			return
		fields.append(
			{
				"fieldname": fieldname,
				"label": label_by_field.get(fieldname, fieldname),
				"fieldtype": ft,
				"value": value,
			}
		)

	for fieldname in order:
		_emit(fieldname)

	# --- Bảng con: items/accounts... (tối đa _MAX_CHILD_ROWS dòng) ---
	tables = {}
	for fieldname in table_fields:
		child_rows = as_dict.get(fieldname) or []
		if not child_rows:
			continue
		child_dt = None
		child_meta = None
		for df in meta.fields:
			if df.fieldname == fieldname:
				child_dt = df.options
				break
		if child_dt:
			child_meta = frappe.get_meta(child_dt)
		# Cột hiển thị bảng con: các field in_list_view (nếu có), else các field
		# không ẩn — giới hạn để bảng gọn.
		columns = []
		if child_meta:
			in_list = [df for df in child_meta.fields if df.in_list_view]
			source = in_list if in_list else child_meta.fields
			for df in source:
				if df.fieldtype in (
					"Section Break",
					"Column Break",
					"Tab Break",
					"HTML",
					"Button",
					"Table",
					"Table MultiSelect",
				):
					continue
				if df.fieldname in _HIDDEN_FIELDS:
					continue
				columns.append(
					{
						"fieldname": df.fieldname,
						"label": df.label or df.fieldname,
						"fieldtype": df.fieldtype,
					}
				)
				if len(columns) >= 8:  # tối đa 8 cột cho gọn
					break
		out_rows = []
		for r in child_rows[:_MAX_CHILD_ROWS]:
			row = {}
			for col in columns:
				row[col["fieldname"]] = r.get(col["fieldname"])
			out_rows.append(row)
		tables[fieldname] = {
			"label": label_by_field.get(fieldname, fieldname),
			"columns": columns,
			"rows": out_rows,
			"total_rows": len(child_rows),
		}

	title_field = meta.get("title_field")
	title = as_dict.get(title_field) if title_field else None
	if _clean_value(title):
		title = name

	return {
		"doctype": doctype,
		"name": name,
		"docstatus": frappe.utils.cint(as_dict.get("docstatus")),
		"title": title,
		"fields": fields,
		"tables": tables,
	}
