# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API in theo lô (batch print) cho SPA /kt.

Màn "In theo lô" chọn nhiều chứng từ cùng loại rồi in gộp thành 1 trang để in
liên tục. Endpoint dưới đây render HTML từng chứng từ bằng frappe.get_print (đúng
Print Format, đúng Jinja/permission của bản in) rồi nối lại bằng dấu ngắt trang.

Chỉ ĐỌC — không ghi gì vào DB. Guard 2 tầng:
- require_accounting_read(): user phải mang role kế toán;
- has_permission(doctype, "read", doc): từng chứng từ phải được phép đọc (tôn
  trọng cả role permission lẫn User Permission trên chứng từ đó).
"""

import json

import frappe
from frappe import _

from vn_accounting.api.guards import require_accounting_read

# Dấu ngắt trang giữa các chứng từ khi in gộp (in ra máy in sẽ sang trang mới).
_PAGE_BREAK = '<div style="page-break-after: always;"></div>'

# Trần số chứng từ in 1 lô — chặn render quá nặng làm treo request.
_MAX_BATCH = 200


@frappe.whitelist()
def get_batch_print_html(doctype, names_json, print_format=None, letterhead=None):
	"""Trả HTML gộp nhiều chứng từ cùng doctype để in theo lô.

	Tham số:
	- doctype: tên DocType của các chứng từ (vd "Journal Entry", "Vietnam Cash Count");
	- names_json: JSON list tên chứng từ (vd '["KKQ-2026-00001", ...]');
	- print_format: tên Print Format áp dụng (bỏ trống → mặc định của doctype);
	- letterhead: tên Letter Head (tùy chọn).

	Trả về dict {doctype, print_format, count, missing, html} — html là chuỗi các
	bản in nối bằng page-break. missing = danh sách tên không tồn tại/không đủ quyền
	đọc (bỏ qua, không throw để lô vẫn in được các chứng từ hợp lệ).
	"""
	require_accounting_read()

	if not doctype:
		frappe.throw(_("Thiếu tham số doctype."))
	if not frappe.db.exists("DocType", doctype):
		frappe.throw(_("DocType {0} không tồn tại.").format(doctype))

	try:
		names = json.loads(names_json) if isinstance(names_json, str) else names_json
	except (ValueError, TypeError):
		frappe.throw(_("Danh sách chứng từ (names_json) không hợp lệ."))
	if not isinstance(names, (list, tuple)) or not names:
		frappe.throw(_("Vui lòng chọn ít nhất một chứng từ để in theo lô."))

	# Chuẩn hóa: loại trùng, giữ thứ tự người dùng chọn, ép chuỗi
	seen = set()
	ordered = []
	for n in names:
		n = frappe.utils.cstr(n).strip()
		if n and n not in seen:
			seen.add(n)
			ordered.append(n)

	if len(ordered) > _MAX_BATCH:
		frappe.throw(
			_("Chỉ in tối đa {0} chứng từ mỗi lô (đang chọn {1}).").format(
				_MAX_BATCH, len(ordered)
			)
		)

	pf = print_format or None
	if pf and not frappe.db.exists("Print Format", pf):
		frappe.throw(_("Print Format {0} không tồn tại.").format(pf))

	parts = []
	missing = []
	for name in ordered:
		if not frappe.db.exists(doctype, name):
			missing.append(name)
			continue
		# has_permission tôn trọng role permission + User Permission trên chứng từ
		if not frappe.has_permission(doctype, "read", doc=name):
			missing.append(name)
			continue
		parts.append(
			frappe.get_print(
				doctype,
				name,
				print_format=pf,
				letterhead=letterhead or None,
				no_letterhead=0 if letterhead else 1,
			)
		)

	if not parts:
		frappe.throw(
			_("Không có chứng từ nào in được (không tồn tại hoặc bạn không có quyền đọc).")
		)

	html = _PAGE_BREAK.join(parts)
	return {
		"doctype": doctype,
		"print_format": pf,
		"count": len(parts),
		"missing": missing,
		"html": html,
	}
