# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Nhập SỐ DƯ BAN ĐẦU từ Excel — wizard 4 bước CÓ HOÀN TÁC cho màn 08 (/kt/so-du-ban-dau).

Tái dùng pattern api/import_excel.py (template → preview → validate → import →
undo) nhưng đích ghi là MỘT Journal Entry is_opening='Yes' (bút toán mở sổ):

- Mỗi dòng Excel = 1 dòng JE: Số tài khoản, Loại đối tượng (KH/NCC/NV) + Mã đối
  tượng (bắt buộc với TK công nợ Receivable/Payable — công nợ đầu kỳ theo TỪNG
  đối tượng), Dư Nợ / Dư Có.
- Chênh lệch Nợ/Có tự đối ứng vào TK 3388 (fallback 1381/331 — chuẩn app, xem
  api/stock.create_opening_stock).
- undo_opening_import: hủy + xóa Journal Entry vừa tạo → GL mở sổ sạch.

Phần lõi thuần Python (spec cột, chuẩn hóa loại đối tượng, kiểm tra dòng) KHÔNG
cần frappe — unit test tại vn_accounting/tests/test_import_opening_core.py.
Endpoint whitelist guard theo pattern api/guards.require_accounting_read.
"""

import json

try:
	import frappe
	from frappe import _
	_whitelist = frappe.whitelist()
except ImportError:  # unit test thuần ngoài bench — không có frappe
	frappe = None

	def _whitelist(fn):
		return fn

	def _(msg):
		return msg

from vn_accounting.api.excel_matching import suggest_mapping  # thuần python

#: Số dòng dữ liệu tối đa 1 file (đồng bộ import_excel.MAX_ROWS)
MAX_ROWS = 5000

#: Nhãn batch gắn vào user_remark của Journal Entry để trace/hoàn tác
BATCH_PREFIX = "VN Opening Import"

# ---------------------------------------------------------------------------
# Lõi thuần Python — spec cột + chuẩn hóa + kiểm tra dòng (unit test được)
# ---------------------------------------------------------------------------

#: Spec cột file Excel số dư ban đầu (dùng chung cho template + suggest_mapping
#: + validate). fieldname là khóa nội bộ của record, KHÔNG phải fieldname DocType.
OPENING_FIELDS = [
	{"fieldname": "account", "label": "Số tài khoản", "fieldtype": "Data", "reqd": 1,
		"aliases": ["tai khoan", "so tk", "tk", "so hieu tai khoan", "account"]},
	{"fieldname": "party_type", "label": "Loại đối tượng", "fieldtype": "Select",
		"options": ["Khách hàng", "Nhà cung cấp", "Nhân viên"],
		"aliases": ["loai doi tuong", "doi tuong", "party type"]},
	{"fieldname": "party", "label": "Mã đối tượng", "fieldtype": "Data",
		"aliases": ["ma doi tuong", "ma kh", "ma ncc", "ma nv", "khach hang",
			"nha cung cap", "nhan vien", "party"]},
	{"fieldname": "opening_debit", "label": "Dư Nợ", "fieldtype": "Currency",
		"aliases": ["du no", "no", "opening debit", "debit", "du no dau ky"]},
	{"fieldname": "opening_credit", "label": "Dư Có", "fieldtype": "Currency",
		"aliases": ["du co", "co", "opening credit", "credit", "du co dau ky"]},
	{"fieldname": "remark", "label": "Diễn giải", "fieldtype": "Data",
		"aliases": ["dien giai", "ghi chu", "noi dung", "remark"]},
]

#: Chuẩn hóa Loại đối tượng: nhãn tiếng Việt (có/không dấu) hoặc tên party_type
#: ERPNext → party_type chuẩn. So khớp không phân biệt hoa thường.
_PARTY_TYPE_MAP = {
	"khách hàng": "Customer",
	"khach hang": "Customer",
	"kh": "Customer",
	"customer": "Customer",
	"nhà cung cấp": "Supplier",
	"nha cung cap": "Supplier",
	"ncc": "Supplier",
	"supplier": "Supplier",
	"nhân viên": "Employee",
	"nhan vien": "Employee",
	"nv": "Employee",
	"employee": "Employee",
}

#: party_type hợp lệ cho dòng số dư công nợ đầu kỳ
VALID_PARTY_TYPES = ("Customer", "Supplier", "Employee")


def normalize_party_type(value):
	"""Chuẩn hóa ô 'Loại đối tượng' → (party_type | None, message lỗi | None).

	Ô trống → (None, None). Giá trị lạ → (None, message tiếng Việt).
	"""
	if value is None:
		return None, None
	raw = str(value).strip()
	if not raw:
		return None, None
	pt = _PARTY_TYPE_MAP.get(raw.lower())
	if not pt:
		return None, _(
			"'{0}' không phải Loại đối tượng hợp lệ (chọn: Khách hàng, Nhà cung cấp, Nhân viên)"
		).format(raw)
	return pt, None


def parse_amount(value, label):
	"""Ép ô tiền về float ≥ 0; ô trống → 0. Raise ValueError với message VN."""
	if value is None or (isinstance(value, str) and not value.strip()):
		return 0.0
	if isinstance(value, (int, float)):
		amount = float(value)
	else:
		try:
			amount = float(str(value).replace(",", "").strip())
		except ValueError:
			raise ValueError(_("'{0}' không phải số (cột {1})").format(value, label))
	if amount < 0:
		raise ValueError(_("Cột {0} không được âm ('{1}')").format(label, value))
	return amount


def build_opening_record(values, mapping, col_index):
	"""Dựng record 1 dòng từ giá trị ô Excel theo mapping {cột → fieldname}.

	Trả về (record, messages): record các khóa account/party_type/party/
	opening_debit/opening_credit/remark đã chuẩn hóa; messages gom lỗi ép kiểu.
	Thuần python — không đụng DB.
	"""
	labels = {f["fieldname"]: f["label"] for f in OPENING_FIELDS}
	valid_fields = set(labels)
	record = {"opening_debit": 0.0, "opening_credit": 0.0}
	messages = []
	for col, fieldname in (mapping or {}).items():
		if not fieldname or fieldname not in valid_fields or col not in col_index:
			continue
		raw = values[col_index[col]] if col_index[col] < len(values) else None
		if fieldname in ("opening_debit", "opening_credit"):
			try:
				record[fieldname] = parse_amount(raw, labels[fieldname])
			except ValueError as e:
				messages.append(str(e))
		elif fieldname == "party_type":
			pt, err = normalize_party_type(raw)
			if err:
				messages.append(err)
			record["party_type"] = pt
		else:
			record[fieldname] = str(raw).strip() if raw is not None else None
	return record, messages


def check_opening_record(record, seen_keys, row_no):
	"""Kiểm tra nghiệp vụ THUẦN 1 dòng (chưa đụng DB) — trả list message lỗi.

	- Thiếu Số tài khoản;
	- Dư Nợ và Dư Có cùng > 0, hoặc cả hai = 0;
	- Có Mã đối tượng nhưng thiếu Loại đối tượng (và ngược lại);
	- Trùng (tài khoản, đối tượng) với dòng trước trong file (seen_keys).
	"""
	messages = []
	account = record.get("account")
	if not account:
		messages.append(_("Thiếu giá trị bắt buộc: Số tài khoản"))
	debit = float(record.get("opening_debit") or 0)
	credit = float(record.get("opening_credit") or 0)
	if debit > 0 and credit > 0:
		messages.append(_("Chỉ nhập MỘT trong hai cột Dư Nợ / Dư Có trên cùng dòng"))
	if debit <= 0 and credit <= 0:
		messages.append(_("Dòng chưa có số dư (Dư Nợ và Dư Có đều trống/0)"))
	party_type = record.get("party_type")
	party = record.get("party")
	if party and not party_type:
		messages.append(_("Có Mã đối tượng nhưng thiếu Loại đối tượng"))
	if party_type and not party:
		messages.append(_("Có Loại đối tượng nhưng thiếu Mã đối tượng"))

	if account:
		key = (str(account).strip(), party_type or "", (party or "").strip())
		if key in seen_keys:
			messages.append(
				_("Trùng tài khoản {0} + đối tượng '{1}' với dòng {2} trong file").format(
					key[0], key[2] or "—", seen_keys[key]
				)
			)
		else:
			seen_keys[key] = row_no
	return messages


# ---------------------------------------------------------------------------
# Helper cần frappe (không whitelist)
# ---------------------------------------------------------------------------

def _check_je_permission(ptype="create"):
	"""Ghi số dư đầu kỳ = tạo Journal Entry → phải có quyền tương ứng trên JE."""
	if not frappe.has_permission("Journal Entry", ptype):
		frappe.throw(
			_("Bạn không có quyền {0} trên Bút toán (Journal Entry)").format(ptype),
			frappe.PermissionError,
		)


def _parse_json(value, label):
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			frappe.throw(_("Tham số {0} không phải JSON hợp lệ").format(label))
	return value


def _resolve_account(company, raw, cache):
	"""Tra TK chi tiết của company theo Số tài khoản (account_number) hoặc tên.

	Trả (account_dict | None, message lỗi | None). account_dict gồm name,
	account_number, account_name, account_type. Cache theo raw để đỡ query lặp.
	"""
	key = str(raw).strip()
	if key in cache:
		return cache[key]

	rows = frappe.get_all(
		"Account",
		filters={"company": company, "is_group": 0, "disabled": 0, "account_number": key},
		fields=["name", "account_number", "account_name", "account_type"],
		limit=2,
	)
	if not rows:
		rows = frappe.get_all(
			"Account",
			filters={"company": company, "is_group": 0, "disabled": 0, "name": key},
			fields=["name", "account_number", "account_name", "account_type"],
			limit=2,
		)
	if not rows:
		result = (None, _(
			"Không tìm thấy tài khoản chi tiết '{0}' của công ty {1}"
		).format(key, company))
	elif len(rows) > 1:
		result = (None, _(
			"Số tài khoản '{0}' khớp nhiều tài khoản — nhập tên tài khoản đầy đủ"
		).format(key))
	else:
		result = (rows[0], None)
	cache[key] = result
	return result


_PARTY_DOCTYPE_LABEL = {
	"Customer": "Khách hàng",
	"Supplier": "Nhà cung cấp",
	"Employee": "Nhân viên",
}


def _resolve_party(party_type, raw, cache):
	"""Tra đối tượng theo mã (name) hoặc tên hiển thị. Trả (name|None, err|None)."""
	key = (party_type, str(raw).strip())
	if key in cache:
		return cache[key]
	name_field = {
		"Customer": "customer_name",
		"Supplier": "supplier_name",
		"Employee": "employee_name",
	}[party_type]
	value = key[1]
	name = frappe.db.get_value(party_type, value, "name")
	if not name:
		name = frappe.db.get_value(party_type, {name_field: value}, "name")
	if not name:
		result = (None, _("'{0}' không tồn tại trong danh mục {1}").format(
			value, _PARTY_DOCTYPE_LABEL[party_type]
		))
	else:
		result = (name, None)
	cache[key] = result
	return result


def _validate_opening_file(company, file_url, mapping):
	"""Đọc + kiểm tra toàn bộ file. Trả (results, lines, totals).

	- results: [{row_no, status, messages}] cho FE hiển thị bước 3;
	- lines: dòng JE đã resolve (account name thật, party name thật) — chỉ các
	  dòng ok, dùng cho bước 4;
	- totals: {total_debit, total_credit}.
	"""
	from vn_accounting.api.import_excel import _read_sheet

	mapping = _parse_json(mapping, "mapping")
	if not isinstance(mapping, dict):
		frappe.throw(_("Tham số mapping phải là JSON {cột → fieldname}"))
	mapped = set(v for v in mapping.values() if v)
	if "account" not in mapped:
		frappe.throw(_("Chưa map cột bắt buộc: Số tài khoản"))
	if "opening_debit" not in mapped and "opening_credit" not in mapped:
		frappe.throw(_("Chưa map cột Dư Nợ / Dư Có"))

	columns, data_rows = _read_sheet(file_url)
	if len(data_rows) > MAX_ROWS:
		frappe.throw(_("File vượt quá {0} dòng dữ liệu — vui lòng tách nhỏ file").format(MAX_ROWS))
	col_index = {col: i for i, col in enumerate(columns)}

	results, lines = [], []
	seen_keys = {}
	acc_cache, party_cache = {}, {}
	total_debit = total_credit = 0.0

	for row_no, values in data_rows:
		record, messages = build_opening_record(values, mapping, col_index)
		messages += check_opening_record(record, seen_keys, row_no)

		account = None
		if record.get("account"):
			account, err = _resolve_account(company, record["account"], acc_cache)
			if err:
				messages.append(err)

		party_type = record.get("party_type")
		party = None
		if party_type and record.get("party"):
			party, err = _resolve_party(party_type, record["party"], party_cache)
			if err:
				messages.append(err)

		# Công nợ đầu kỳ theo TỪNG đối tượng: TK Receivable/Payable bắt buộc có đối tượng
		if account and account["account_type"] in ("Receivable", "Payable") and not party_type:
			messages.append(_(
				"Tài khoản công nợ {0} phải nhập theo từng đối tượng — điền Loại đối tượng + Mã đối tượng"
			).format(account["account_number"] or account["name"]))

		if messages:
			results.append({"row_no": row_no, "status": "error", "messages": messages})
			continue

		debit = float(record.get("opening_debit") or 0)
		credit = float(record.get("opening_credit") or 0)
		total_debit += debit
		total_credit += credit
		lines.append({
			"row_no": row_no,
			"account": account["name"],
			"party_type": party_type,
			"party": party,
			"debit": debit,
			"credit": credit,
			"remark": record.get("remark"),
		})
		results.append({"row_no": row_no, "status": "ok", "messages": []})

	return results, lines, {"total_debit": total_debit, "total_credit": total_credit}


def _counter_account(company):
	"""TK đối ứng chênh lệch mở sổ — 3388 phải trả khác, fallback 1381/331
	(chuẩn app: api/stock.create_opening_stock)."""
	from vn_accounting.api.stock import _leaf_account

	account = _leaf_account(company, "3388", "1381", "331")
	if not account:
		frappe.throw(_(
			"Không tìm thấy tài khoản đối ứng mở sổ (3388/1381/331) của công ty {0} — "
			"kiểm tra hệ thống tài khoản."
		).format(company))
	return account


# ---------------------------------------------------------------------------
# API whitelist — 4 bước + hoàn tác
# ---------------------------------------------------------------------------

@_whitelist
def get_opening_template():
	"""Bước 1 — File Excel mẫu nhập số dư ban đầu. Trả {file_url, file_name, fields}.

	Sheet "DuLieu": Số tài khoản (*), Loại đối tượng, Mã đối tượng, Dư Nợ, Dư Có,
	Diễn giải. Sheet "HuongDan" giải thích từng cột.
	"""
	_check_je_permission("create")

	import io

	import openpyxl
	from openpyxl.styles import Alignment, Font, PatternFill
	from openpyxl.utils import get_column_letter

	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "DuLieu"
	header_font = Font(bold=True, color="FFFFFF")
	header_fill = PatternFill("solid", fgColor="2F5597")
	for idx, f in enumerate(OPENING_FIELDS, start=1):
		label = f["label"] + (" (*)" if f.get("reqd") else "")
		cell = ws.cell(row=1, column=idx, value=label)
		cell.font = header_font
		cell.fill = header_fill
		cell.alignment = Alignment(horizontal="center")
		ws.column_dimensions[get_column_letter(idx)].width = max(18, len(label) + 6)
	ws.freeze_panes = "A2"

	notes = {
		"account": "Số hiệu TK chi tiết trong hệ thống TK (vd 1111, 131, 331) hoặc tên tài khoản đầy đủ",
		"party_type": "Bắt buộc với TK công nợ (131/331…): Khách hàng / Nhà cung cấp / Nhân viên",
		"party": "Mã (hoặc tên) khách hàng / nhà cung cấp / nhân viên — mỗi đối tượng 1 dòng",
		"opening_debit": "Số dư Nợ đầu kỳ — chỉ nhập MỘT trong hai cột Dư Nợ / Dư Có",
		"opening_credit": "Số dư Có đầu kỳ — chỉ nhập MỘT trong hai cột Dư Nợ / Dư Có",
		"remark": "Ghi chú dòng (tùy chọn)",
	}
	guide = wb.create_sheet("HuongDan")
	guide.append(["Nhãn cột", "Kiểu dữ liệu", "Bắt buộc", "Ghi chú"])
	for cell in guide[1]:
		cell.font = Font(bold=True)
	for f in OPENING_FIELDS:
		guide.append([
			f["label"],
			f["fieldtype"],
			"Có" if f.get("reqd") else "",
			notes.get(f["fieldname"], ""),
		])
	for col, width in zip("ABCD", (26, 14, 10, 80)):
		guide.column_dimensions[col].width = width

	bio = io.BytesIO()
	wb.save(bio)
	file_doc = frappe.get_doc({
		"doctype": "File",
		"file_name": "mau_so_du_ban_dau.xlsx",
		"is_private": 1,
		"content": bio.getvalue(),
	}).insert(ignore_permissions=True)

	return {
		"file_url": file_doc.file_url,
		"file_name": file_doc.file_name,
		"fields": [
			{"fieldname": f["fieldname"], "label": f["label"], "reqd": f.get("reqd") or 0}
			for f in OPENING_FIELDS
		],
	}


@_whitelist
def preview_opening(file_url, limit=20):
	"""Bước 2 — Đọc file đã upload: xem trước + gợi ý mapping cột → field.

	Trả {columns, rows, total_rows, suggested_mapping}.
	"""
	_check_je_permission("create")

	from datetime import date, datetime

	from frappe.utils import cint

	from vn_accounting.api.import_excel import _read_sheet

	limit = cint(limit) or 20
	columns, data_rows = _read_sheet(file_url)

	def cell(v):
		if isinstance(v, (datetime, date)):
			return str(v)
		return v

	return {
		"columns": columns,
		"rows": [[cell(v) for v in values] for _rn, values in data_rows[:limit]],
		"total_rows": len(data_rows),
		"suggested_mapping": suggest_mapping(columns, OPENING_FIELDS),
	}


@_whitelist
def validate_opening_rows(company, file_url, mapping):
	"""Bước 3 — Kiểm tra toàn bộ dòng, KHÔNG ghi DB.

	Trả {rows: [{row_no, status, messages}], total, ok, error, total_debit,
	total_credit, difference, counter_account}: difference ≠ 0 → phần chênh sẽ
	đối ứng vào counter_account (3388) khi ghi sổ.
	"""
	from vn_accounting.api.guards import require_accounting_read

	require_accounting_read(company)
	_check_je_permission("create")

	results, _lines, totals = _validate_opening_file(company, file_url, mapping)
	ok = sum(1 for r in results if r["status"] == "ok")
	difference = totals["total_debit"] - totals["total_credit"]
	return {
		"rows": results,
		"total": len(results),
		"ok": ok,
		"error": len(results) - ok,
		"total_debit": totals["total_debit"],
		"total_credit": totals["total_credit"],
		"difference": difference,
		"counter_account": _counter_account(company) if abs(difference) > 0.005 else None,
	}


@_whitelist
def import_opening_balances(company, file_url, mapping, posting_date=None):
	"""Bước 4 — Ghi số dư ban đầu: tạo 1 Journal Entry is_opening='Yes' + submit.

	Mỗi dòng file = 1 dòng JE (account + party_type/party + Nợ/Có). Nếu tổng
	Nợ ≠ tổng Có, thêm dòng đối ứng vào TK 3388 (fallback 1381/331). CHỈ ghi khi
	toàn bộ dòng hợp lệ — file có dòng lỗi thì trả lại danh sách lỗi, không ghi gì.

	Trả {journal_entry, total_debit, total_credit, line_count, counter_account,
	counter_amount, batch_label} — journal_entry dùng cho undo_opening_import.
	"""
	from frappe.utils import flt, now, nowdate

	from vn_accounting.api.guards import require_accounting_read

	require_accounting_read(company)
	_check_je_permission("create")
	_check_je_permission("submit")

	results, lines, totals = _validate_opening_file(company, file_url, mapping)
	errors = [r for r in results if r["status"] == "error"]
	if errors:
		frappe.throw(_(
			"File còn {0} dòng lỗi — sửa hết lỗi ở bước Kiểm tra rồi mới ghi sổ. "
			"Dòng lỗi đầu tiên (dòng {1}): {2}"
		).format(len(errors), errors[0]["row_no"], "; ".join(errors[0]["messages"])))
	if not lines:
		frappe.throw(_("File không có dòng dữ liệu hợp lệ nào để ghi sổ."))

	batch_label = "{0} {1}".format(BATCH_PREFIX, now())
	accounts = []
	for ln in lines:
		row = {
			"account": ln["account"],
			"debit_in_account_currency": flt(ln["debit"]),
			"credit_in_account_currency": flt(ln["credit"]),
		}
		if ln["party_type"] and ln["party"]:
			row["party_type"] = ln["party_type"]
			row["party"] = ln["party"]
		if ln.get("remark"):
			row["user_remark"] = ln["remark"]
		accounts.append(row)

	total_debit = flt(totals["total_debit"])
	total_credit = flt(totals["total_credit"])
	difference = flt(total_debit - total_credit)
	counter_account = None
	if abs(difference) > 0.005:
		counter_account = _counter_account(company)
		accounts.append({
			"account": counter_account,
			"debit_in_account_currency": flt(-difference) if difference < 0 else 0.0,
			"credit_in_account_currency": flt(difference) if difference > 0 else 0.0,
			"user_remark": _("Đối ứng chênh lệch số dư mở sổ"),
		})

	doc = frappe.get_doc({
		"doctype": "Journal Entry",
		"voucher_type": "Opening Entry",
		"is_opening": "Yes",
		"company": company,
		"posting_date": posting_date or nowdate(),
		"user_remark": _("Nhập số dư ban đầu từ Excel — {0}").format(batch_label),
		"accounts": accounts,
	})
	doc.flags.ignore_vn_books_closing = True
	doc.insert(ignore_permissions=True)
	doc.submit()

	return {
		"journal_entry": doc.name,
		"total_debit": total_debit,
		"total_credit": total_credit,
		"line_count": len(lines),
		"counter_account": counter_account,
		"counter_amount": abs(difference) if counter_account else 0.0,
		"batch_label": batch_label,
	}


@_whitelist
def undo_opening_import(journal_entry):
	"""Hoàn tác — hủy + xóa Journal Entry mở sổ do import_opening_balances tạo.

	Chỉ nhận JE is_opening='Yes' có nhãn batch "VN Opening Import" trong
	user_remark (không cho xóa nhầm bút toán khác). Trả {journal_entry, deleted}.
	"""
	if not journal_entry:
		frappe.throw(_("Thiếu tham số journal_entry"))
	if not frappe.db.exists("Journal Entry", journal_entry):
		frappe.throw(_("Bút toán {0} không tồn tại").format(journal_entry))

	doc = frappe.get_doc("Journal Entry", journal_entry)

	from vn_accounting.api.guards import require_accounting_read

	require_accounting_read(doc.company)
	_check_je_permission("cancel")
	_check_je_permission("delete")

	if doc.is_opening != "Yes" or BATCH_PREFIX not in (doc.user_remark or ""):
		frappe.throw(_(
			"Bút toán {0} không phải bút toán nhập số dư ban đầu từ Excel — không thể hoàn tác ở đây."
		).format(journal_entry))

	if doc.docstatus == 1:
		doc.flags.ignore_vn_books_closing = True
		doc.cancel()
	# Xóa sạch sổ cái của bút toán đã hủy (GL gốc + GL đảo, Payment Ledger) —
	# cùng việc AccountsController.on_trash làm, nhưng phải làm TRƯỚC delete_doc
	# vì frappe kiểm tra dynamic link (GL Entry → voucher_no) trước khi on_trash chạy.
	frappe.db.delete("GL Entry", {"voucher_type": "Journal Entry", "voucher_no": doc.name})
	frappe.db.delete(
		"Payment Ledger Entry", {"voucher_type": "Journal Entry", "voucher_no": doc.name}
	)
	frappe.delete_doc("Journal Entry", doc.name, force=False)
	return {"journal_entry": journal_entry, "deleted": True}
