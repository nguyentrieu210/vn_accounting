# -*- coding: utf-8 -*-
"""Chi phí không hợp lý — liệt kê chi phí KHÔNG được trừ khi quyết toán thuế TNDN.

Tương đương báo cáo MISA "Chi phí không hợp lý" (catalog mục 13 — Chi phí-lãi lỗ).

GHI CHÚ THIẾT KẾ (quan trọng): app CHƯA có custom field đánh dấu "không hợp lệ
thuế" trên bút toán/chứng từ (đã tra setup/fields_*.py + doctype — không có
vn_non_deductible hay tương đương). Vì vậy report LẤY XẤP XỈ theo thông lệ kế
toán VN: toàn bộ phát sinh Nợ các TK 811* (chi phí khác — phạt vi phạm hành
chính, phạt chậm nộp thuế, chi không hóa đơn chứng từ...) là nhóm chi phí
thường bị loại khi quyết toán thuế TNDN. Khi nào bổ sung field đánh dấu trên
từng chứng từ thì mở rộng điều kiện tại EXPENSE_COND bên dưới.

Nguồn: GL Entry (is_cancelled = 0) join Account, account_number like '811%'.
Cột: ngày, chứng từ, tài khoản, đối tượng, diễn giải, PS Nợ, PS Có (ghi giảm),
số tiền = Nợ − Có. Loại voucher_type 'Period Closing Voucher' (kết chuyển 911).

v16: frappe.db.sql tham số hóa — không nội suy input vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

NOTE = (
	"Ghi chú: app chưa có trường đánh dấu 'chi phí không hợp lệ thuế' trên từng chứng từ — "
	"báo cáo tạm lấy toàn bộ phát sinh TK 811* (chi phí khác) làm chi phí không hợp lý. "
	"Kế toán tự rà thêm các khoản vượt định mức trên TK 6xx khi quyết toán thuế TNDN."
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters), _(NOTE)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 170},
		{"fieldname": "party", "label": _("Đối tượng"), "fieldtype": "Data", "width": 140},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 240},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "so_tien", "label": _("Chi phí không hợp lý"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date

	rows = frappe.db.sql(
		"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no, gle.account,
			gle.party, gle.remarks, gle.debit as ps_no, gle.credit as ps_co
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.voucher_type != 'Period Closing Voucher'
			and acc.account_number like '811%%'
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.posting_date, gle.voucher_no, gle.account
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	tot_no = tot_co = 0.0
	for r in rows:
		ps_no = flt(r.ps_no)
		ps_co = flt(r.ps_co)
		data.append(
			{
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"account": r.account,
				"party": r.party,
				"remarks": r.remarks,
				"ps_no": ps_no or None,
				"ps_co": ps_co or None,
				"so_tien": ps_no - ps_co,
				"currency": currency,
			}
		)
		tot_no += ps_no
		tot_co += ps_co

	if data:
		data.append(
			{
				"remarks": _("TỔNG CỘNG"),
				"ps_no": tot_no,
				"ps_co": tot_co,
				"so_tien": tot_no - tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
