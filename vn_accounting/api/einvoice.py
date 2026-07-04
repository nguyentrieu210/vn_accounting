# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Hóa đơn điện tử — chuyển trạng thái HĐĐT CÓ KIỂM SOÁT.

Trạng thái HĐĐT (vn_einvoice_status) trên Sales Invoice là Select allow_on_submit
nên mặc định ai cũng đặt bất kỳ giá trị nào (kể cả nhảy cóc 'Chưa phát hành' →
'Đã hủy') qua desk. Endpoint này ép chỉ cho phép các chuyển trạng thái HỢP LỆ theo
vòng đời hóa đơn, ghi log timeline, để dùng từ SPA thay cho việc set thẳng field.

Vòng đời hợp lệ:
  Chưa phát hành ──phat_hanh──▶ Đã phát hành
  Đã phát hành   ──dieu_chinh─▶ Đã điều chỉnh
  Đã phát hành   ──thay_the───▶ Đã thay thế
  Đã phát hành   ──huy────────▶ Đã hủy

Lưu ý: đây là trạng thái theo dõi NỘI BỘ, không thay cho phát hành pháp lý (ký số,
cấp mã CQT) — việc đó cần nền tảng HĐĐT được cấp phép.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from vn_accounting.api.guards import require_accounting_read

# action -> (các trạng thái nguồn hợp lệ, trạng thái đích)
_TRANSITIONS = {
	"phat_hanh": (("Chưa phát hành", ""), "Đã phát hành"),
	"dieu_chinh": (("Đã phát hành",), "Đã điều chỉnh"),
	"thay_the": (("Đã phát hành",), "Đã thay thế"),
	"huy": (("Đã phát hành",), "Đã hủy"),
}

_ACTION_LABEL = {
	"phat_hanh": "phát hành",
	"dieu_chinh": "điều chỉnh",
	"thay_the": "thay thế",
	"huy": "hủy",
}


@frappe.whitelist()
def set_einvoice_status(invoice, action, doctype="Sales Invoice"):
	"""Chuyển trạng thái HĐĐT của 1 chứng từ theo action hợp lệ.

	Args:
		invoice: tên Sales Invoice.
		action: 'phat_hanh' | 'dieu_chinh' | 'thay_the' | 'huy'.
		doctype: mặc định 'Sales Invoice'.

	Trả {name, old_status, new_status}. Throw nếu action không hợp lệ hoặc chuyển
	trạng thái không được phép từ trạng thái hiện tại.
	"""
	if doctype != "Sales Invoice":
		frappe.throw(_("Chỉ hỗ trợ chuyển trạng thái HĐĐT cho Sales Invoice."))
	if action not in _TRANSITIONS:
		frappe.throw(_("Hành động không hợp lệ: {0}").format(action))

	company = frappe.db.get_value(doctype, invoice, "company")
	if not company:
		frappe.throw(_("Không tìm thấy chứng từ {0}.").format(invoice))
	require_accounting_read(company)

	sources, target = _TRANSITIONS[action]
	old_status = frappe.db.get_value(doctype, invoice, "vn_einvoice_status") or ""

	if old_status == target:
		frappe.throw(_("Hóa đơn {0} đã ở trạng thái '{1}'.").format(invoice, target))
	if old_status not in sources:
		frappe.throw(
			_("Không thể {0} hóa đơn đang ở trạng thái '{1}'. Chỉ {0} được từ: {2}.").format(
				_ACTION_LABEL[action], old_status or _("(trống)"), ", ".join(s or _("(trống)") for s in sources)
			)
		)

	# Riêng 'phat_hanh' yêu cầu chứng từ đã ghi sổ (docstatus = 1)
	if action == "phat_hanh":
		docstatus = frappe.db.get_value(doctype, invoice, "docstatus")
		if docstatus != 1:
			frappe.throw(_("Phải ghi sổ hóa đơn {0} trước khi phát hành.").format(invoice))

	doc = frappe.get_doc(doctype, invoice)
	doc.db_set("vn_einvoice_status", target, update_modified=True)
	doc.add_comment(
		"Info",
		_("Chuyển trạng thái HĐĐT: {0} → {1} ({2})").format(
			old_status or _("(trống)"), target, _ACTION_LABEL[action]
		),
	)

	# Phát hành: cấp số hóa đơn kế tiếp từ danh mục mẫu số/ký hiệu (nếu khai báo)
	allocated = None
	if action == "phat_hanh":
		allocated = _allocate_number_from_template(doc)

	return {
		"name": invoice,
		"old_status": old_status,
		"new_status": target,
		"allocated_number": allocated,
	}


def _allocate_number_from_template(doc):
	"""Cấp số hóa đơn kế tiếp từ Vietnam E-Invoice Template khớp với hóa đơn.

	Khớp theo (company, form_no, serial) đang "Đang sử dụng". Khóa dòng FOR UPDATE
	để 2 phiên phát hành đồng thời không cấp trùng số. Tăng current_number; nếu
	hóa đơn CHƯA có số (vn_einvoice_number trống — số nhập tay từ provider được
	giữ nguyên) thì gán số vừa cấp. Trả số đã cấp (int) hoặc None nếu không có
	mẫu khớp / hóa đơn đã có số.
	"""
	form_no = doc.get("vn_einvoice_form_no")
	serial = doc.get("vn_einvoice_serial")
	if not form_no or not serial:
		return None

	tpl_name = frappe.db.get_value(
		"Vietnam E-Invoice Template",
		{
			"company": doc.company,
			"form_no": form_no,
			"serial": serial,
			"status": "Đang sử dụng",
		},
		"name",
	)
	if not tpl_name:
		return None

	# Khóa dòng mẫu để cấp số tuần tự, không trùng khi phát hành đồng thời
	row = frappe.db.sql(
		"""select from_number, current_number from `tabVietnam E-Invoice Template`
		where name = %s for update""",
		tpl_name,
		as_dict=True,
	)
	if not row:
		return None
	from_number = int(row[0].from_number or 1)
	current = int(row[0].current_number or 0)
	next_number = max(current + 1, from_number)
	frappe.db.set_value(
		"Vietnam E-Invoice Template", tpl_name, "current_number", next_number
	)

	if not doc.get("vn_einvoice_number"):
		doc.db_set("vn_einvoice_number", str(next_number), update_modified=True)
		doc.add_comment(
			"Info",
			_("Cấp số hóa đơn {0} từ mẫu {1} (mẫu số {2} — ký hiệu {3}).").format(
				next_number, tpl_name, form_no, serial
			),
		)
	return next_number


@frappe.whitelist()
def get_templates(company):
	"""Danh mục mẫu số/ký hiệu hóa đơn ĐANG SỬ DỤNG của 1 công ty — cho select
	"Mẫu số"/"Ký hiệu" trên form lập hóa đơn (SalesEInvoiceTab).

	Trả list {name, form_no, serial, invoice_type, from_number, current_number}.
	"""
	require_accounting_read(company)
	return frappe.get_all(
		"Vietnam E-Invoice Template",
		filters={"company": company, "status": "Đang sử dụng"},
		fields=["name", "form_no", "serial", "invoice_type", "from_number", "current_number"],
		order_by="form_no asc, serial asc",
	)


# Loại HĐ điều chỉnh/thay thế được phép lập, và trạng thái ĐÍCH của hóa đơn gốc
# tương ứng (áp khi gốc đã ở "Đã phát hành"). "Chiết khấu" không đổi trạng thái gốc.
_ADJ_TYPES = ("Điều chỉnh", "Thay thế", "Chiết khấu")
_ADJ_TARGET_STATUS = {
	"Điều chỉnh": "Đã điều chỉnh",
	"Thay thế": "Đã thay thế",
}


@frappe.whitelist()
def create_adjustment_invoice(original_invoice, adj_type, reason=None):
	"""Lập hóa đơn điều chỉnh / thay thế / chiết khấu từ 1 hóa đơn gốc.

	Tạo Sales Invoice NHÁP mới (chưa ghi sổ) sao chép khách hàng + các dòng hàng
	của hóa đơn gốc, giữ liên kết ngược qua vn_original_invoice và đánh dấu
	vn_einvoice_type = adj_type. Nếu hóa đơn gốc đã ở trạng thái "Đã phát hành"
	thì cập nhật trạng thái gốc tương ứng ("Điều chỉnh" → "Đã điều chỉnh",
	"Thay thế" → "Đã thay thế"; "Chiết khấu" giữ nguyên) và ghi log timeline.

	Args:
		original_invoice: tên Sales Invoice gốc.
		adj_type: "Điều chỉnh" | "Thay thế" | "Chiết khấu".
		reason: lý do (tùy chọn) — ghi vào remarks HĐ mới và log gốc.

	Trả {new_invoice, original, type}. Throw nếu adj_type không hợp lệ hoặc
	không tìm thấy hóa đơn gốc.

	Lưu ý: HĐ mới KHÔNG tự ghi sổ — kế toán rà soát/điều chỉnh số liệu (VD nhập
	số âm cho HĐ điều chỉnh giảm) rồi mới ghi sổ và phát hành. Số tiền các dòng
	sao chép nguyên từ gốc, chưa suy luận chênh lệch điều chỉnh.
	"""
	if adj_type not in _ADJ_TYPES:
		frappe.throw(
			_("Loại hóa đơn không hợp lệ: {0}. Chỉ hỗ trợ: {1}.").format(
				adj_type, ", ".join(_ADJ_TYPES)
			)
		)

	if not frappe.db.exists("Sales Invoice", original_invoice):
		frappe.throw(_("Không tìm thấy hóa đơn gốc {0}.").format(original_invoice))

	original = frappe.get_doc("Sales Invoice", original_invoice)
	company = original.company
	require_accounting_read(company)

	# ---- Tạo Sales Invoice nháp mới, sao chép dòng hàng từ gốc ----
	items = []
	for row in original.items:
		item = {
			"item_code": row.item_code,
			"qty": row.qty,
			"rate": row.rate,
		}
		if getattr(row, "warehouse", None):
			item["warehouse"] = row.warehouse
		items.append(item)

	new_data = {
		"doctype": "Sales Invoice",
		"company": company,
		"customer": original.customer,
		"set_posting_time": 1,
		"posting_date": nowdate(),
		"items": items,
		"vn_original_invoice": original_invoice,
		"vn_einvoice_type": adj_type,
		"vn_einvoice_status": "Chưa phát hành",
		"remarks": reason,
	}

	# Sao chép bảng thuế nếu hóa đơn gốc có áp dụng
	if original.get("taxes_and_charges"):
		new_data["taxes_and_charges"] = original.taxes_and_charges
	if original.get("taxes"):
		new_data["taxes"] = [
			{
				"charge_type": t.charge_type,
				"account_head": t.account_head,
				"description": t.description,
				"rate": t.rate,
				"row_id": t.row_id,
				"cost_center": t.cost_center,
			}
			for t in original.taxes
		]

	new = frappe.get_doc(new_data).insert(ignore_permissions=True)

	# ---- Cập nhật trạng thái hóa đơn gốc nếu đã phát hành ----
	target_status = _ADJ_TARGET_STATUS.get(adj_type)
	if target_status and (original.get("vn_einvoice_status") or "") == "Đã phát hành":
		src = frappe.get_doc("Sales Invoice", original_invoice)
		src.db_set("vn_einvoice_status", target_status, update_modified=True)
		src.add_comment(
			"Info",
			_("Lập hóa đơn {0} {1} — trạng thái HĐ gốc: Đã phát hành → {2}.").format(
				adj_type, new.name, target_status
			),
		)
	else:
		# Vẫn ghi log liên kết trên gốc để tra soát chuỗi hóa đơn
		src = frappe.get_doc("Sales Invoice", original_invoice)
		src.add_comment(
			"Info",
			_("Đã lập hóa đơn {0} liên kết: {1}.").format(adj_type, new.name),
		)

	return {"new_invoice": new.name, "original": original_invoice, "type": adj_type}


# ---------------------------------------------------------------------------
# Nhận hóa đơn MUA VÀO — gắn thông tin HĐĐT đầu vào cho Purchase Invoice đã ghi sổ
# ---------------------------------------------------------------------------
@frappe.whitelist()
def list_pending_purchase_einvoices(company, limit=50):
	"""Danh sách Purchase Invoice ĐÃ GHI SỔ nhưng CHƯA gắn số hóa đơn đầu vào
	(vn_einvoice_number trống) — màn "Nhận hóa đơn" phân hệ Mua hàng.

	Returns list [{name, supplier, supplier_name, posting_date, grand_total,
	status}] posting_date giảm dần. SQL tham số hóa (IFNULL để bắt cả NULL).
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)
	rows = frappe.db.sql(
		"""
		SELECT name, supplier, supplier_name, posting_date, grand_total, status
		FROM `tabPurchase Invoice`
		WHERE company = %(company)s
		  AND docstatus = 1
		  AND IFNULL(vn_einvoice_number, '') = ''
		ORDER BY posting_date DESC, creation DESC
		LIMIT %(limit)s
		""",
		{"company": company, "limit": limit},
		as_dict=True,
	)
	for r in rows:
		r["grand_total"] = flt(r.get("grand_total"))
	return rows


@frappe.whitelist()
def attach_purchase_einvoice(
	purchase_invoice, number, invoice_date=None, lookup_code=None, form_no=None, serial=None
):
	"""Gắn thông tin hóa đơn đầu vào (số HĐ, ngày HĐ, mã tra cứu, mẫu số/ký hiệu)
	cho Purchase Invoice ĐÃ GHI SỔ — nghiệp vụ "Nhận hóa đơn" khi hàng đã về /
	chứng từ đã ghi sổ mà hóa đơn NCC đến sau.

	Field vn_einvoice_* trên Purchase Invoice là allow_on_submit nên cập nhật sau
	ghi sổ hợp lệ; ghi log timeline để tra soát. Trả {name, vn_einvoice_number,
	vn_einvoice_date}. Throw nếu chứng từ chưa ghi sổ hoặc đã có số hóa đơn.
	"""
	if not frappe.db.exists("Purchase Invoice", purchase_invoice):
		frappe.throw(_("Không tìm thấy chứng từ mua hàng {0}.").format(purchase_invoice))

	info = frappe.db.get_value(
		"Purchase Invoice",
		purchase_invoice,
		["company", "docstatus", "vn_einvoice_number"],
		as_dict=True,
	)
	require_accounting_read(info.company)

	if cint(info.docstatus) != 1:
		frappe.throw(
			_("Chứng từ {0} chưa ghi sổ — ghi sổ trước rồi mới gắn hóa đơn đầu vào.").format(
				purchase_invoice
			)
		)
	if (info.vn_einvoice_number or "").strip():
		frappe.throw(
			_("Chứng từ {0} đã gắn hóa đơn số {1} — không gắn đè.").format(
				purchase_invoice, info.vn_einvoice_number
			)
		)

	number = (number or "").strip()
	if not number:
		frappe.throw(_("Vui lòng nhập số hóa đơn."))
	iso_date = None
	if invoice_date:
		iso_date = getdate(invoice_date)

	# Cảnh báo mềm nếu trùng (cùng NCC + số HĐ) — vẫn cho gắn, ghi rõ vào timeline
	supplier = frappe.db.get_value("Purchase Invoice", purchase_invoice, "supplier")
	dup = frappe.db.get_value(
		"Purchase Invoice",
		{
			"supplier": supplier,
			"vn_einvoice_number": number,
			"docstatus": 1,
			"name": ("!=", purchase_invoice),
		},
		"name",
	)

	doc = frappe.get_doc("Purchase Invoice", purchase_invoice)
	doc.db_set("vn_einvoice_number", number, update_modified=True)
	if iso_date:
		doc.db_set("vn_einvoice_date", iso_date, update_modified=True)
	if (lookup_code or "").strip():
		doc.db_set("vn_einvoice_lookup_code", lookup_code.strip(), update_modified=True)
	if (form_no or "").strip():
		doc.db_set("vn_einvoice_form_no", form_no.strip(), update_modified=True)
	if (serial or "").strip():
		doc.db_set("vn_einvoice_serial", serial.strip(), update_modified=True)

	msg = _("Nhận hóa đơn đầu vào: số {0}{1}{2}").format(
		number,
		_(" · ngày {0}").format(iso_date) if iso_date else "",
		_(" · mã tra cứu {0}").format(lookup_code.strip()) if (lookup_code or "").strip() else "",
	)
	if dup:
		msg += _(" — CẢNH BÁO: trùng số hóa đơn với chứng từ {0} (cùng NCC).").format(dup)
	doc.add_comment("Info", msg)

	return {
		"name": purchase_invoice,
		"vn_einvoice_number": number,
		"vn_einvoice_date": str(iso_date) if iso_date else None,
		"duplicate_of": dup,
	}
