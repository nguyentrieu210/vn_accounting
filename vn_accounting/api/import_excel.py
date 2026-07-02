# -*- coding: utf-8 -*-
"""API Wizard nhập liệu Excel 4 bước cho SPA /kt (design màn 11).

Luồng: get_template (tải file mẫu) → preview (đọc file + gợi ý mapping)
→ validate_rows (kiểm tra, KHÔNG ghi DB) → do_import (insert/update từng
dòng, gắn comment "VN Import <timestamp>" để trace) → undo_import (hoàn tác).

Hỗ trợ DocType: Customer, Supplier, Item (đặc tả cột trong
``vn_accounting.api.excel_matching.FIELD_SPECS``).

Gọi từ frontend:
	/api/method/vn_accounting.api.import_excel.<ten_ham>

Mọi hàm kiểm tra ``frappe.has_permission(doctype, "create")``; không dùng
raw SQL (chỉ ORM frappe.db.* — tham số hóa sẵn).
"""

import io
import json
from datetime import date, datetime

import frappe
from frappe import _
from frappe.utils import cint, getdate, now

from vn_accounting.api.excel_matching import (
	FIELD_SPECS,
	VARIANTS,
	get_fields,
	suggest_mapping,
)

#: Chế độ ghi của do_import
MODES = ("insert", "update")

#: Số dòng dữ liệu tối đa cho 1 batch (tránh nghẽn request đồng bộ)
MAX_ROWS = 5000


# ---------------------------------------------------------------------------
# Helper nội bộ (không whitelist)
# ---------------------------------------------------------------------------

def _get_spec(doctype):
	"""Trả về spec của doctype; chặn DocType ngoài danh sách hỗ trợ."""
	spec = FIELD_SPECS.get(doctype)
	if not spec:
		frappe.throw(
			_("DocType {0} không được hỗ trợ nhập Excel. Hỗ trợ: {1}").format(
				frappe.bold(doctype), ", ".join(FIELD_SPECS)
			)
		)
	return spec


def _check_permission(doctype, ptype="create"):
	"""Kiểm tra quyền trên doctype, throw PermissionError nếu thiếu."""
	_get_spec(doctype)
	if not frappe.has_permission(doctype, ptype):
		frappe.throw(
			_("Bạn không có quyền {0} trên {1}").format(ptype, doctype),
			frappe.PermissionError,
		)


def _parse_json(value, label):
	"""Parse tham số JSON từ HTTP (chấp nhận sẵn dict/list đã parse)."""
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			frappe.throw(_("Tham số {0} không phải JSON hợp lệ").format(label))
	return value


def _read_sheet(file_url):
	"""Đọc sheet đầu tiên của file xlsx đã upload (frappe File).

	:return: (columns, data_rows) — columns: list tên cột (dòng 1);
		data_rows: list (row_no, [giá trị...]) bỏ qua dòng trống hoàn toàn,
		row_no đánh theo số dòng thật trong Excel (dòng tiêu đề = 1).
	"""
	if not file_url:
		frappe.throw(_("Thiếu tham số file_url"))

	file_name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not file_name:
		frappe.throw(_("Không tìm thấy file đã upload: {0}").format(file_url))

	file_doc = frappe.get_doc("File", file_name)
	content = file_doc.get_content()
	if isinstance(content, str):
		content = content.encode("utf-8")

	import openpyxl

	try:
		wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
	except Exception:
		frappe.throw(_("Không đọc được file Excel — vui lòng dùng định dạng .xlsx"))

	ws = wb.worksheets[0]
	rows_iter = ws.iter_rows(values_only=True)
	header = next(rows_iter, None)
	if not header or all(v is None for v in header):
		frappe.throw(_("File không có dòng tiêu đề (dòng 1)"))

	columns = []
	for idx, val in enumerate(header, start=1):
		columns.append(str(val).strip() if val is not None else _("Cột {0}").format(idx))

	data_rows = []
	for row_no, values in enumerate(rows_iter, start=2):
		values = list(values[: len(columns)])
		if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
			continue
		data_rows.append((row_no, values))
		if len(data_rows) > MAX_ROWS:
			frappe.throw(
				_("File vượt quá {0} dòng dữ liệu — vui lòng tách nhỏ file").format(MAX_ROWS)
			)
	wb.close()
	return columns, data_rows


def _convert_value(value, field):
	"""Ép kiểu giá trị ô Excel theo fieldtype; raise ValueError nếu sai kiểu."""
	if value is None or (isinstance(value, str) and not value.strip()):
		return None
	ft = field["fieldtype"]
	if ft in ("Currency", "Float"):
		if isinstance(value, (int, float)):
			return float(value)
		try:
			return float(str(value).replace(",", "").strip())
		except ValueError:
			raise ValueError(
				_("'{0}' không phải số (cột {1})").format(value, field["label"])
			)
	if ft == "Int":
		try:
			return int(float(str(value).replace(",", "").strip()))
		except ValueError:
			raise ValueError(
				_("'{0}' không phải số nguyên (cột {1})").format(value, field["label"])
			)
	if ft == "Check":
		s = str(value).strip().lower()
		if s in ("1", "x", "yes", "true", "co", "có"):
			return 1
		if s in ("0", "no", "false", "khong", "không"):
			return 0
		raise ValueError(
			_("'{0}' không phải giá trị Có/Không hợp lệ (cột {1}, nhập 1/0)").format(
				value, field["label"]
			)
		)
	if ft == "Date":
		if isinstance(value, (datetime, date)):
			return getdate(value)
		try:
			return getdate(str(value).strip())
		except Exception:
			raise ValueError(
				_("'{0}' không phải ngày hợp lệ (cột {1})").format(value, field["label"])
			)
	return str(value).strip()


def _validate_mapping(doctype, mapping):
	"""Kiểm tra mapping {cột → fieldname}: fieldname phải thuộc spec (chặn
	ghi vào field ngoài danh sách), field bắt buộc phải được map.

	:return: dict {fieldname: field spec} của các field hợp lệ.
	"""
	fields = get_fields(doctype, "full")
	fields_by_name = {f["fieldname"]: f for f in fields}

	invalid = [fn for fn in mapping.values() if fn and fn not in fields_by_name]
	if invalid:
		frappe.throw(_("Fieldname không hợp lệ trong mapping: {0}").format(", ".join(invalid)))

	mapped = set(v for v in mapping.values() if v)
	missing = [f["label"] for f in fields if f.get("reqd") and f["fieldname"] not in mapped]
	if missing:
		frappe.throw(
			_("Chưa map cột bắt buộc: {0}").format(", ".join(missing))
		)
	return fields_by_name


def _build_record(values, mapping, col_index, fields_by_name, messages):
	"""Dựng dict {fieldname: giá trị đã ép kiểu} cho 1 dòng.

	Lỗi ép kiểu được gom vào ``messages`` thay vì raise, để báo đủ lỗi 1 lần.
	"""
	record = {}
	for col, fieldname in mapping.items():
		if not fieldname or col not in col_index:
			continue
		field = fields_by_name[fieldname]
		raw = values[col_index[col]] if col_index[col] < len(values) else None
		try:
			record[fieldname] = _convert_value(raw, field)
		except ValueError as e:
			messages.append(str(e))
	return record


def _check_row(doctype, record, fields_by_name, seen_keys, row_no, messages):
	"""Kiểm tra nghiệp vụ 1 dòng: bắt buộc, Select hợp lệ, Link tồn tại,
	trùng khóa trong file và trong DB. Trả về key_value (để theo dõi trùng)."""
	spec = FIELD_SPECS[doctype]
	key_field = spec["key_field"]

	for fieldname, field in fields_by_name.items():
		value = record.get(fieldname)
		if field.get("reqd") and value in (None, ""):
			messages.append(_("Thiếu giá trị bắt buộc: {0}").format(field["label"]))
			continue
		if value in (None, ""):
			continue
		if field["fieldtype"] == "Select" and value not in field["options"]:
			messages.append(
				_("'{0}' không hợp lệ (cột {1}, chọn một trong: {2})").format(
					value, field["label"], ", ".join(field["options"])
				)
			)
		elif field["fieldtype"] == "Link" and not frappe.db.exists(field["options"], value):
			messages.append(
				_("'{0}' không tồn tại trong danh mục {1} (cột {2})").format(
					value, _(field["options"]), field["label"]
				)
			)

	key_value = record.get(key_field)
	if key_value:
		if key_value in seen_keys:
			messages.append(
				_("Trùng '{0}' với dòng {1} trong file").format(key_value, seen_keys[key_value])
			)
		else:
			seen_keys[key_value] = row_no
	return key_value


# ---------------------------------------------------------------------------
# API whitelist
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_template(doctype, variant="basic"):
	"""Bước 1 — Sinh file Excel mẫu cho DocType, trả về URL frappe File.

	File gồm sheet "DuLieu" (dòng 1 = label tiếng Việt, cột bắt buộc đánh
	dấu (*)) và sheet "HuongDan" (fieldname ↔ label ↔ kiểu ↔ ghi chú).

	:param doctype: Customer | Supplier | Item.
	:param variant: "basic" (cột tối thiểu) | "full" (đủ cột mở rộng).
	:return: {file_url, file_name, fields}
	"""
	_check_permission(doctype, "create")
	if variant not in VARIANTS:
		variant = "basic"
	fields = get_fields(doctype, variant)

	import openpyxl
	from openpyxl.styles import Alignment, Font, PatternFill
	from openpyxl.utils import get_column_letter

	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "DuLieu"
	header_font = Font(bold=True, color="FFFFFF")
	header_fill = PatternFill("solid", fgColor="2F5597")
	for idx, f in enumerate(fields, start=1):
		label = f["label"] + (" (*)" if f.get("reqd") else "")
		cell = ws.cell(row=1, column=idx, value=label)
		cell.font = header_font
		cell.fill = header_fill
		cell.alignment = Alignment(horizontal="center")
		ws.column_dimensions[get_column_letter(idx)].width = max(18, len(label) + 6)
	ws.freeze_panes = "A2"

	guide = wb.create_sheet("HuongDan")
	guide.append(["Fieldname", "Nhãn cột", "Kiểu dữ liệu", "Bắt buộc", "Ghi chú"])
	for cell in guide[1]:
		cell.font = Font(bold=True)
	for f in fields:
		if f["fieldtype"] == "Select":
			note = "Chọn một trong: " + ", ".join(f["options"])
		elif f["fieldtype"] == "Link":
			note = "Phải tồn tại trong danh mục " + f["options"]
		elif f["fieldtype"] == "Check":
			note = "Nhập 1/0 hoặc Có/Không"
		elif f["fieldtype"] in ("Currency", "Float", "Int"):
			note = "Số, không kèm ký hiệu tiền tệ"
		elif f["fieldtype"] == "Date":
			note = "Ngày dạng YYYY-MM-DD hoặc định dạng ngày của Excel"
		else:
			note = ""
		if f.get("default") not in (None, ""):
			note = (note + "; " if note else "") + "Mặc định: {0}".format(f["default"])
		guide.append([f["fieldname"], f["label"], f["fieldtype"], "Có" if f.get("reqd") else "", note])
	for col, width in zip("ABCDE", (24, 28, 14, 10, 60)):
		guide.column_dimensions[col].width = width

	bio = io.BytesIO()
	wb.save(bio)

	file_doc = frappe.get_doc({
		"doctype": "File",
		"file_name": "mau_nhap_{0}_{1}.xlsx".format(frappe.scrub(doctype), variant),
		"is_private": 1,
		"content": bio.getvalue(),
	}).insert(ignore_permissions=True)

	return {
		"file_url": file_doc.file_url,
		"file_name": file_doc.file_name,
		"fields": fields,
	}


@frappe.whitelist()
def preview(file_url, doctype, limit=20):
	"""Bước 2 — Đọc file xlsx đã upload, trả về dữ liệu xem trước + gợi ý
	mapping cột Excel → fieldname (match theo label không dấu).

	:param file_url: file_url của frappe File (kết quả upload).
	:param doctype: Customer | Supplier | Item.
	:param limit: số dòng xem trước (mặc định 20).
	:return: {columns, rows, total_rows, suggested_mapping}
	"""
	_check_permission(doctype, "create")
	limit = cint(limit) or 20
	columns, data_rows = _read_sheet(file_url)
	fields = get_fields(doctype, "full")

	def cell(v):
		if isinstance(v, (datetime, date)):
			return str(v)
		return v

	return {
		"columns": columns,
		"rows": [[cell(v) for v in values] for _rn, values in data_rows[:limit]],
		"total_rows": len(data_rows),
		"suggested_mapping": suggest_mapping(columns, fields),
	}


@frappe.whitelist()
def validate_rows(file_url, doctype, mapping):
	"""Bước 3 — Kiểm tra toàn bộ dòng theo mapping, KHÔNG ghi DB.

	Kiểm tra: đủ cột bắt buộc, kiểu dữ liệu, Select/Link hợp lệ, trùng khóa
	trong file, trùng khóa với DB (frappe.db.exists — chế độ Thêm mới sẽ lỗi,
	chế độ Cập nhật sẽ ghi đè).

	:param mapping: dict/JSON {tên cột Excel → fieldname}.
	:return: {rows: [{row_no, status: "ok"|"error", messages: []}],
		total, ok, error}
	"""
	_check_permission(doctype, "create")
	mapping = _parse_json(mapping, "mapping")
	fields_by_name = _validate_mapping(doctype, mapping)
	spec = _get_spec(doctype)
	columns, data_rows = _read_sheet(file_url)
	col_index = {col: i for i, col in enumerate(columns)}

	results = []
	seen_keys = {}
	for row_no, values in data_rows:
		messages = []
		record = _build_record(values, mapping, col_index, fields_by_name, messages)
		key_value = _check_row(doctype, record, fields_by_name, seen_keys, row_no, messages)
		if key_value and frappe.db.exists(doctype, {spec["key_field"]: key_value}):
			messages.append(
				_("'{0}' đã tồn tại trên hệ thống — chế độ Thêm mới sẽ báo lỗi, "
					"chế độ Cập nhật sẽ ghi đè").format(key_value)
			)
		results.append({
			"row_no": row_no,
			"status": "error" if messages else "ok",
			"messages": messages,
		})

	ok = sum(1 for r in results if r["status"] == "ok")
	return {"rows": results, "total": len(results), "ok": ok, "error": len(results) - ok}


@frappe.whitelist()
def do_import(file_url, doctype, mapping, mode="insert"):
	"""Bước 4 — Nhập dữ liệu trong 1 batch: insert/update từng dòng.

	- mode="insert": chỉ thêm mới, dòng trùng khóa (đã tồn tại) → failed.
	- mode="update": upsert — bản ghi tồn tại thì cập nhật field được map,
	  chưa tồn tại thì thêm mới.

	Mỗi dòng chạy trong savepoint riêng — 1 dòng lỗi không hỏng cả batch.
	Mỗi bản ghi được gắn comment "VN Import <timestamp>" để trace/hoàn tác.

	:return: {created: [names], updated: [names],
		failed: [{row_no, error}], batch_label}
	"""
	_check_permission(doctype, "create")
	if mode not in MODES:
		frappe.throw(_("mode phải là insert hoặc update"))
	if mode == "update":
		_check_permission(doctype, "write")

	mapping = _parse_json(mapping, "mapping")
	fields_by_name = _validate_mapping(doctype, mapping)
	spec = _get_spec(doctype)
	key_field = spec["key_field"]
	columns, data_rows = _read_sheet(file_url)
	col_index = {col: i for i, col in enumerate(columns)}

	batch_label = "VN Import {0}".format(now())
	created, updated, failed = [], [], []
	seen_keys = {}

	for row_no, values in data_rows:
		savepoint = "vn_import_row"
		frappe.db.savepoint(savepoint)
		try:
			messages = []
			record = _build_record(values, mapping, col_index, fields_by_name, messages)
			key_value = _check_row(doctype, record, fields_by_name, seen_keys, row_no, messages)
			if messages:
				raise frappe.ValidationError("; ".join(messages))

			existing = (
				frappe.db.get_value(doctype, {key_field: key_value}, "name")
				if key_value
				else None
			)
			if existing and mode == "insert":
				raise frappe.ValidationError(
					_("'{0}' đã tồn tại ({1}) — chọn chế độ Cập nhật nếu muốn ghi đè").format(
						key_value, existing
					)
				)

			if existing:
				doc = frappe.get_doc(doctype, existing)
				doc.update({k: v for k, v in record.items() if v is not None})
				doc.save()
				updated.append(doc.name)
			else:
				payload = {"doctype": doctype}
				for fieldname, field in fields_by_name.items():
					if record.get(fieldname) in (None, "") and field.get("default") not in (None, ""):
						payload[fieldname] = field["default"]
				payload.update({k: v for k, v in record.items() if v is not None})
				doc = frappe.get_doc(payload).insert()
				created.append(doc.name)

			doc.add_comment("Comment", batch_label)
		except Exception as e:
			frappe.db.rollback(save_point=savepoint)
			failed.append({"row_no": row_no, "error": str(e)})

	return {
		"created": created,
		"updated": updated,
		"failed": failed,
		"batch_label": batch_label,
	}


@frappe.whitelist()
def undo_import(names_json, doctype):
	"""Hoàn tác — Xóa các bản ghi vừa tạo bởi do_import.

	Chỉ xóa được khi bản ghi CHƯA có chứng từ khác liên kết
	(LinkExistsError được bọc, trả thông báo rõ thay vì lỗi 500).

	:param names_json: list/JSON các name cần xóa (lấy từ created của do_import).
	:return: {deleted: [names], failed: [{name, error}]}
	"""
	_check_permission(doctype, "create")
	_check_permission(doctype, "delete")
	names = _parse_json(names_json, "names_json")
	if not isinstance(names, (list, tuple)):
		frappe.throw(_("names_json phải là danh sách tên bản ghi"))

	deleted, failed = [], []
	for name in names:
		savepoint = "vn_undo_row"
		frappe.db.savepoint(savepoint)
		try:
			frappe.delete_doc(doctype, name)
			deleted.append(name)
		except frappe.LinkExistsError:
			frappe.db.rollback(save_point=savepoint)
			failed.append({
				"name": name,
				"error": _(
					"Không thể xóa {0}: đã có chứng từ khác liên kết tới bản ghi này. "
					"Gỡ liên kết trước khi hoàn tác."
				).format(name),
			})
		except frappe.DoesNotExistError:
			frappe.db.rollback(save_point=savepoint)
			failed.append({"name": name, "error": _("Bản ghi {0} không tồn tại").format(name)})
		except Exception as e:
			frappe.db.rollback(save_point=savepoint)
			failed.append({"name": name, "error": str(e)})

	return {"deleted": deleted, "failed": failed}
