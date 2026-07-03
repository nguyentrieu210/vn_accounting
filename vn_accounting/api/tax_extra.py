# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API nhóm tờ khai thuế MỞ RỘNG (đợt D) — nguồn cho màn Thuế của SPA /kt.

4 tờ khai nhập liệu, mỗi tờ là một DocType submittable riêng (KHÔNG đụng
Vietnam Tax Declaration 01/GTGT đang chạy):

- 01/TTĐB  → Vietnam Excise Tax Declaration    (thuế tiêu thụ đặc biệt)
- 01/TAIN  → Vietnam Resource Tax Declaration  (thuế tài nguyên)
- 02/GTGT  → Vietnam VAT Investment Declaration (GTGT dự án đầu tư đề nghị hoàn)
- 03/GTGT  → Vietnam VAT Direct Declaration    (GTGT trực tiếp trên doanh thu)

Endpoint đọc dữ liệu cho FE đi qua đây (frappe.get_all server-side — v16 chặn
field-permission qua client get_list). Guard: require_accounting_read ở dòng đầu.
"""

import frappe
from frappe import _

from vn_accounting.api.guards import get_allowed_companies, require_accounting_read
from vn_accounting.utils.tax_extra_common import DIRECT_VAT_GROUPS

#: Danh mục 4 loại tờ khai mở rộng: mã mẫu → doctype + nhãn + print format.
EXTRA_DECLARATION_TYPES = [
	{
		"code": "01/TTĐB",
		"doctype": "Vietnam Excise Tax Declaration",
		"label": "Tờ khai thuế tiêu thụ đặc biệt",
		"print_format": "To Khai Thue TTDB 01TTDB",
		"default_period_type": "Tháng",
	},
	{
		"code": "01/TAIN",
		"doctype": "Vietnam Resource Tax Declaration",
		"label": "Tờ khai thuế tài nguyên",
		"print_format": "To Khai Thue Tai Nguyen 01TAIN",
		"default_period_type": "Tháng",
	},
	{
		"code": "02/GTGT",
		"doctype": "Vietnam VAT Investment Declaration",
		"label": "Tờ khai thuế GTGT dự án đầu tư",
		"print_format": "To Khai 02 GTGT",
		"default_period_type": "Tháng",
	},
	{
		"code": "03/GTGT",
		"doctype": "Vietnam VAT Direct Declaration",
		"label": "Tờ khai thuế GTGT trực tiếp trên doanh thu",
		"print_format": "To Khai 03 GTGT",
		"default_period_type": "Quý",
	},
]

_DOCTYPE_BY_CODE = {t["code"]: t["doctype"] for t in EXTRA_DECLARATION_TYPES}

#: Field danh sách chung của cả 4 doctype (cùng khuôn header kỳ tính thuế).
_LIST_FIELDS = [
	"name",
	"company",
	"status",
	"docstatus",
	"period_type",
	"fiscal_year_number",
	"period_number",
	"creation",
]


@frappe.whitelist()
def get_extra_tax_defaults(company=None):
	"""Danh mục loại tờ khai mở rộng + company user được phép + nhóm ngành 03/GTGT.

	FE gọi 1 lần khi vào màn Thuế để dựng nút "Lập tờ khai" và form nhập liệu.
	company (tùy chọn): nếu truyền thì kiểm tra luôn quyền truy cập company đó.
	"""
	if company:
		require_accounting_read(company)
	else:
		require_accounting_read()
	return {
		"types": EXTRA_DECLARATION_TYPES,
		"companies": get_allowed_companies(),
		"direct_vat_groups": [
			{"group": g, "rate": r} for g, r in DIRECT_VAT_GROUPS.items()
		],
	}


@frappe.whitelist()
def list_extra_declarations(company=None, limit=50):
	"""Danh sách tờ khai của CẢ 4 doctype mở rộng, mới nhất trước.

	- company (tùy chọn): lọc theo 1 company (kiểm tra quyền); không truyền thì
	  lấy theo toàn bộ company user được phép (User Permission).
	- Trả về list dict có thêm khóa ``doctype`` + ``code`` để FE mở đúng chi tiết.
	"""
	if company:
		require_accounting_read(company)
		companies = [company]
	else:
		require_accounting_read()
		companies = get_allowed_companies()
	if not companies:
		return []

	limit = min(int(limit or 50), 200)
	rows = []
	for t in EXTRA_DECLARATION_TYPES:
		for d in frappe.get_all(
			t["doctype"],
			filters={"company": ["in", companies]},
			fields=_LIST_FIELDS,
			order_by="creation desc",
			limit=limit,
		):
			d["doctype"] = t["doctype"]
			d["code"] = t["code"]
			d["type_label"] = t["label"]
			rows.append(d)
	rows.sort(key=lambda d: str(d.get("creation") or ""), reverse=True)
	return rows[:limit]


@frappe.whitelist()
def get_extra_declaration(code, name):
	"""Đọc 1 tờ khai mở rộng theo mã mẫu + tên — kèm bảng dòng đầy đủ.

	Đi qua frappe.get_doc (tôn trọng role permission của doctype); guard công ty
	theo chính company trên tờ khai.
	"""
	doctype = _DOCTYPE_BY_CODE.get(code)
	if not doctype:
		frappe.throw(_("Loại tờ khai không hợp lệ: {0}").format(code))
	doc = frappe.get_doc(doctype, name)
	require_accounting_read(doc.company)
	doc.check_permission("read")
	return doc.as_dict()
