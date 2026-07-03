# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Công cụ công nợ — nhân bản MISA AMIS mục "Tiện ích" công nợ, 3 nghiệp vụ:

Tab 1 — ĐỐI TRỪ CHỨNG TỪ (Payment Reconciliation):
    Phân bổ số tiền của các Payment Entry CHƯA phân bổ hết (unallocated_amount > 0)
    vào các hóa đơn còn nợ (SI/PI outstanding > 0) của CÙNG một đối tượng. Dùng
    ``erpnext.accounts.utils.reconcile_against_document`` — đúng hàm lõi mà chính
    Payment Reconciliation của ERPNext gọi: nó append references vào Payment Entry đã
    ghi sổ, cập nhật GL + outstanding của hóa đơn (an toàn hơn tự sửa doc submitted).

Tab 2 — BÙ TRỪ CÔNG NỢ 131 ↔ 331 (KH đồng thời là NCC):
    Với đối tượng vừa là Customer vừa Supplier (khớp theo tên/MST), lập Journal Entry
    bù trừ: Nợ 331 (party Supplier) / Có 131 (party Customer) = số bù trừ. Chặn vượt
    min(nợ phải thu, nợ phải trả). GL đảo công nợ 2 phía.

Tab 3 — NHẮC NỢ (công nợ phải thu quá hạn):
    Danh sách Sales Invoice outstanding > 0 và due_date < as_of, nhóm theo Khách hàng
    kèm số ngày quá hạn lớn nhất. Gửi email là việc ngoài phạm vi (cần cấu hình SMTP)
    nên FE để nút DISABLED — KHÔNG giả lập.

Mọi endpoint gọi require_accounting_read(company) ở dòng đầu (guards.py). Đọc số liệu
bằng frappe.get_all / SQL tham số hóa server-side (né field-permission v16). TK 131/331
giải theo số hiệu (COA TT99 group → leaf), cùng phong cách api/advance.py.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from vn_accounting.api.guards import require_accounting_read


# ---------------------------------------------------------------------------
# Helper chung
# ---------------------------------------------------------------------------

def _receivable_accounts(company):
    """Danh sách TK phải thu (account_type='Receivable', số hiệu 131) leaf của company."""
    return frappe.get_all(
        "Account",
        filters={
            "company": company,
            "account_type": "Receivable",
            "is_group": 0,
        },
        pluck="name",
    )


def _payable_accounts(company):
    """Danh sách TK phải trả (account_type='Payable', số hiệu 331) leaf của company."""
    return frappe.get_all(
        "Account",
        filters={
            "company": company,
            "account_type": "Payable",
            "is_group": 0,
        },
        pluck="name",
    )


def _leaf_by_number(company, *prefixes):
    """TK leaf (is_group=0) đầu tiên có account_number bắt đầu bằng một trong prefixes."""
    for p in prefixes:
        if not p:
            continue
        row = frappe.get_all(
            "Account",
            filters={
                "company": company,
                "is_group": 0,
                "disabled": 0,
                "account_number": ("like", f"{p}%"),
            },
            pluck="name",
            order_by="account_number, name",
            limit=1,
        )
        if row:
            return row[0]
    return None


def _receivable_account(company):
    """TK 131 (phải thu KH) để ghi Có khi bù trừ. Ưu tiên account_type Receivable +
    số hiệu 131; fallback account_type Receivable bất kỳ. None nếu không có."""
    acc = _leaf_by_number(company, "131")
    if acc and frappe.db.get_value("Account", acc, "account_type") == "Receivable":
        return acc
    accs = _receivable_accounts(company)
    return accs[0] if accs else None


def _payable_account(company):
    """TK 331 (phải trả NCC) để ghi Nợ khi bù trừ. Ưu tiên account_type Payable +
    số hiệu 331; fallback account_type Payable bất kỳ. None nếu không có."""
    acc = _leaf_by_number(company, "331")
    if acc and frappe.db.get_value("Account", acc, "account_type") == "Payable":
        return acc
    accs = _payable_accounts(company)
    return accs[0] if accs else None


def _receivable_outstanding(company, customer):
    """Tổng công nợ PHẢI THU còn lại của 1 Customer = SUM outstanding_amount các Sales
    Invoice đã ghi sổ (docstatus=1) của customer thuộc company."""
    row = frappe.db.sql(
        """
        SELECT COALESCE(SUM(outstanding_amount), 0) AS bal
        FROM `tabSales Invoice`
        WHERE company = %(company)s AND customer = %(party)s AND docstatus = 1
        """,
        {"company": company, "party": customer},
        as_dict=True,
    )
    return flt(row[0]["bal"]) if row else 0.0


def _payable_outstanding(company, supplier):
    """Tổng công nợ PHẢI TRẢ còn lại của 1 Supplier = SUM outstanding_amount các
    Purchase Invoice đã ghi sổ (docstatus=1) của supplier thuộc company."""
    row = frappe.db.sql(
        """
        SELECT COALESCE(SUM(outstanding_amount), 0) AS bal
        FROM `tabPurchase Invoice`
        WHERE company = %(company)s AND supplier = %(party)s AND docstatus = 1
        """,
        {"company": company, "party": supplier},
        as_dict=True,
    )
    return flt(row[0]["bal"]) if row else 0.0


# ===========================================================================
# TAB 1 — ĐỐI TRỪ CHỨNG TỪ (Payment Reconciliation)
# ===========================================================================

@frappe.whitelist()
def get_unallocated_payments(company, party_type, party):
    """Danh sách Payment Entry CHƯA phân bổ hết của một đối tượng.

    Payment Entry docstatus=1 của party (party_type='Customer' → payment_type='Receive';
    'Supplier' → 'Pay') còn ``unallocated_amount`` > 0 — tức tiền đã thu/chi nhưng chưa
    đối trừ hết vào hóa đơn nào.

    Returns list [{name, posting_date, payment_type, paid_amount, unallocated_amount,
    reference_no}] sắp theo posting_date tăng dần. Guard require_accounting_read(company).
    """
    require_accounting_read(company)
    if party_type not in ("Customer", "Supplier"):
        frappe.throw(_("Loại đối tượng {0} không hợp lệ — chỉ Customer hoặc Supplier.").format(party_type))
    if not party:
        frappe.throw(_("Vui lòng chọn đối tượng."))

    rows = frappe.get_all(
        "Payment Entry",
        filters={
            "company": company,
            "party_type": party_type,
            "party": party,
            "docstatus": 1,
            "unallocated_amount": (">", 0),
        },
        fields=[
            "name",
            "posting_date",
            "payment_type",
            "paid_amount",
            "unallocated_amount",
            "reference_no",
        ],
        order_by="posting_date asc, name asc",
    )
    for r in rows:
        r["paid_amount"] = flt(r.get("paid_amount"))
        r["unallocated_amount"] = flt(r.get("unallocated_amount"))
    return rows


@frappe.whitelist()
def get_outstanding_invoices(company, party_type, party):
    """Hóa đơn CÒN NỢ của một đối tượng — TÁI DÙNG api/payment.get_outstanding_invoices.

    Giữ 1 endpoint duy nhất cho FE công cụ công nợ (khỏi gọi chéo module payment); logic
    ủy quyền hoàn toàn cho payment.py (Purchase Invoice/Supplier hoặc Sales Invoice/Customer,
    docstatus=1, outstanding_amount != 0, sắp theo posting_date).
    """
    from vn_accounting.api.payment import get_outstanding_invoices as _impl

    return _impl(company, party_type, party)


def _reconcile_arg(company, party_type, party, pe_name, pe_unallocated, invoice_doctype, invoice, amount):
    """Dựng 1 frappe._dict tham số cho erpnext...reconcile_against_document.

    Đọc lại outstanding của hóa đơn từ DB (không tin FE) + chặn vượt công nợ hóa đơn.
    QUAN TRỌNG: với voucher là Payment Entry, ERPNext (check_if_advance_entry_modified)
    so ``unadjusted_amount`` với ``unallocated_amount`` của CHÍNH Payment Entry — KHÔNG
    phải outstanding hóa đơn; đặt sai sẽ báo "Payment Entry has been modified".
    """
    info = frappe.db.get_value(
        invoice_doctype,
        invoice,
        ["company", "grand_total", "outstanding_amount", "docstatus", "debit_to"]
        if invoice_doctype == "Sales Invoice"
        else ["company", "grand_total", "outstanding_amount", "docstatus", "credit_to"],
        as_dict=True,
    )
    if not info:
        frappe.throw(_("Không tìm thấy hóa đơn {0}.").format(invoice))
    if info.company != company:
        frappe.throw(_("Hóa đơn {0} không thuộc công ty {1}.").format(invoice, company))
    if info.docstatus != 1:
        frappe.throw(_("Hóa đơn {0} chưa ghi sổ.").format(invoice))

    inv_outstanding = flt(info.outstanding_amount)
    if flt(amount) > inv_outstanding + 0.01:
        frappe.throw(
            _("Số đối trừ {0} vào hóa đơn {1} vượt công nợ còn lại {2}.").format(
                flt(amount), invoice, inv_outstanding
            )
        )

    # TK công nợ của chính hóa đơn (131 với SI / 331 với PI).
    party_account = info.get("debit_to") or info.get("credit_to")
    # dr_or_cr: khi đối trừ, phần allocate ghi NGƯỢC chiều dư công nợ hóa đơn.
    #   SI (dư Nợ 131) → credit_in_account_currency; PI (dư Có 331) → debit_in_account_currency.
    dr_or_cr = (
        "credit_in_account_currency"
        if invoice_doctype == "Sales Invoice"
        else "debit_in_account_currency"
    )
    return frappe._dict(
        {
            "voucher_type": "Payment Entry",
            "voucher_no": pe_name,
            "against_voucher_type": invoice_doctype,
            "against_voucher": invoice,
            "account": party_account,
            "party_type": party_type,
            "party": party,
            "is_advance": "No",
            "dr_or_cr": dr_or_cr,
            # unadjusted_amount = unallocated của Payment Entry (khớp modified-check của ERPNext)
            "unadjusted_amount": flt(pe_unallocated),
            "unreconciled_amount": flt(pe_unallocated),
            "allocated_amount": flt(amount),
        }
    )


@frappe.whitelist()
def reconcile(company, party_type, party, payment_name, allocations):
    """Đối trừ 1 Payment Entry chưa phân bổ vào các hóa đơn còn nợ.

    - allocations: list [{invoice, amount}] (nhận cả JSON string). Mỗi phần tử phân bổ
      ``amount`` từ unallocated của Payment Entry vào ``invoice`` (SI nếu party_type=
      'Customer', PI nếu 'Supplier').
    - Chặn: tổng phân bổ ≤ unallocated_amount của Payment Entry; từng dòng ≤ outstanding
      của hóa đơn; hóa đơn/Payment Entry phải cùng company + party.

    Dùng erpnext.accounts.utils.reconcile_against_document (hàm lõi của Payment
    Reconciliation): append references vào Payment Entry, cập nhật GL + giảm outstanding
    hóa đơn. Trả {payment: name, allocated_total, count}. Guard require_accounting_read.
    """
    require_accounting_read(company)
    if party_type not in ("Customer", "Supplier"):
        frappe.throw(_("Loại đối tượng {0} không hợp lệ — chỉ Customer hoặc Supplier.").format(party_type))
    if not party:
        frappe.throw(_("Vui lòng chọn đối tượng."))
    if not payment_name:
        frappe.throw(_("Vui lòng chọn chứng từ thanh toán cần đối trừ."))

    if isinstance(allocations, str):
        allocations = json.loads(allocations or "[]")
    allocations = allocations or []

    invoice_doctype = "Sales Invoice" if party_type == "Customer" else "Purchase Invoice"

    # ---- Kiểm Payment Entry: company, party, unallocated còn đủ ----
    pe = frappe.db.get_value(
        "Payment Entry",
        payment_name,
        ["company", "party_type", "party", "docstatus", "unallocated_amount"],
        as_dict=True,
    )
    if not pe:
        frappe.throw(_("Không tìm thấy chứng từ thanh toán {0}.").format(payment_name))
    if pe.company != company:
        frappe.throw(_("Chứng từ {0} không thuộc công ty {1}.").format(payment_name, company))
    if pe.docstatus != 1:
        frappe.throw(_("Chứng từ {0} chưa ghi sổ.").format(payment_name))
    if pe.party_type != party_type or pe.party != party:
        frappe.throw(_("Chứng từ {0} không thuộc đối tượng đã chọn.").format(payment_name))

    unallocated = flt(pe.unallocated_amount)
    if unallocated <= 0:
        frappe.throw(_("Chứng từ {0} đã phân bổ hết — không còn số để đối trừ.").format(payment_name))

    # ---- Dựng args + kiểm tổng phân bổ / từng dòng ----
    args = []
    allocated_total = 0.0
    for a in allocations:
        a = a or {}
        inv = (a.get("invoice") or "").strip()
        amt = flt(a.get("amount"))
        if not inv or amt <= 0:
            continue
        # _reconcile_arg đã chặn amt > outstanding của hóa đơn (dùng số DB, không tin FE).
        arg = _reconcile_arg(
            company, party_type, party, payment_name, unallocated, invoice_doctype, inv, amt
        )
        args.append(arg)
        allocated_total += amt

    if not args:
        frappe.throw(_("Chưa chọn hóa đơn nào để đối trừ (hoặc số tiền = 0)."))
    allocated_total = flt(allocated_total)
    if allocated_total > unallocated + 0.01:
        frappe.throw(
            _("Tổng đối trừ {0} vượt số chưa phân bổ {1} của chứng từ.").format(
                allocated_total, unallocated
            )
        )

    from erpnext.accounts.utils import reconcile_against_document

    reconcile_against_document(args)

    return {"payment": payment_name, "allocated_total": allocated_total, "count": len(args)}


# ===========================================================================
# TAB 2 — BÙ TRỪ CÔNG NỢ 131 ↔ 331
# ===========================================================================

@frappe.whitelist()
def get_mutual_parties(company):
    """Danh sách đối tượng vừa là Customer VỪA là Supplier (KH đồng thời là NCC).

    Khớp theo TÊN (customer_name == supplier_name, so sánh không phân biệt hoa/thường
    sau khi trim) HOẶC theo MÃ SỐ THUẾ (tax_id trùng, khác rỗng). Với mỗi cặp trả kèm
    công nợ phải thu (SI outstanding) và phải trả (PI outstanding) hiện tại.

    Returns list [{customer, customer_name, supplier, supplier_name, tax_id,
    receivable, payable, offsetable}] — offsetable = min(receivable, payable) > 0.
    Guard require_accounting_read(company).
    """
    require_accounting_read(company)

    customers = frappe.get_all(
        "Customer",
        fields=["name", "customer_name", "tax_id"],
    )
    suppliers = frappe.get_all(
        "Supplier",
        fields=["name", "supplier_name", "tax_id"],
    )

    # Chỉ mục NCC theo tên chuẩn hóa + theo MST.
    def _norm(s):
        return (s or "").strip().lower()

    sup_by_name = {}
    sup_by_tax = {}
    for s in suppliers:
        sup_by_name.setdefault(_norm(s.get("supplier_name")), s)
        tax = (s.get("tax_id") or "").strip()
        if tax:
            sup_by_tax.setdefault(tax, s)

    pairs = []
    seen = set()
    for c in customers:
        sup = None
        tax = (c.get("tax_id") or "").strip()
        if tax and tax in sup_by_tax:
            sup = sup_by_tax[tax]
        if not sup:
            sup = sup_by_name.get(_norm(c.get("customer_name")))
        if not sup:
            continue
        key = (c["name"], sup["name"])
        if key in seen:
            continue
        seen.add(key)

        receivable = _receivable_outstanding(company, c["name"])
        payable = _payable_outstanding(company, sup["name"])
        pairs.append(
            {
                "customer": c["name"],
                "customer_name": c.get("customer_name"),
                "supplier": sup["name"],
                "supplier_name": sup.get("supplier_name"),
                "tax_id": tax or (sup.get("tax_id") or ""),
                "receivable": receivable,
                "payable": payable,
                "offsetable": flt(min(receivable, payable)),
            }
        )

    # Ưu tiên hiển thị cặp bù trừ được (offsetable lớn) lên trước.
    pairs.sort(key=lambda p: p["offsetable"], reverse=True)
    return pairs


@frappe.whitelist()
def offset(company, customer, supplier, amount, posting_date=None):
    """Bù trừ công nợ 131 ↔ 331 — tạo + ghi sổ Journal Entry.

    Định khoản: Nợ 331 (party=Supplier) / Có 131 (party=Customer) = ``amount``. Sau bút
    toán: công nợ phải trả NCC giảm (Nợ 331) và công nợ phải thu KH giảm (Có 131) cùng
    một lượng — bù trừ chéo.

    Chặn: amount > 0 và amount ≤ min(nợ phải thu KH, nợ phải trả NCC). Customer/Supplier
    phải tồn tại. Trả {journal_entry, amount, receivable_before, payable_before}.

    Guard require_accounting_read + JE insert/submit (ignore_permissions, cùng phong cách
    api/advance.settle_advance). KHÔNG commit — request thật do Frappe tự commit; verify
    tự rollback.
    """
    require_accounting_read(company)
    if not customer or not supplier:
        frappe.throw(_("Vui lòng chọn cả Khách hàng và Nhà cung cấp."))
    if not frappe.db.exists("Customer", customer):
        frappe.throw(_("Khách hàng {0} không tồn tại.").format(customer))
    if not frappe.db.exists("Supplier", supplier):
        frappe.throw(_("Nhà cung cấp {0} không tồn tại.").format(supplier))

    amount = flt(amount)
    if amount <= 0:
        frappe.throw(_("Số bù trừ phải lớn hơn 0."))

    receivable = _receivable_outstanding(company, customer)
    payable = _payable_outstanding(company, supplier)
    cap = flt(min(receivable, payable))
    if cap <= 0:
        frappe.throw(
            _("Không thể bù trừ: phải thu KH = {0}, phải trả NCC = {1}.").format(receivable, payable)
        )
    if amount > cap + 0.01:
        frappe.throw(
            _("Số bù trừ {0} vượt mức tối đa {1} = min(phải thu {2}, phải trả {3}).").format(
                amount, cap, receivable, payable
            )
        )

    default_cc = frappe.get_cached_value("Company", company, "cost_center")

    # Phân bổ số bù trừ vào TỪNG hóa đơn còn nợ (cũ nhất trước) để GIẢM outstanding thật:
    #   - phía KH: ghi Có 131 (đúng debit_to của mỗi SI) + reference_name = SI
    #   - phía NCC: ghi Nợ 331 (đúng credit_to của mỗi PI) + reference_name = PI
    # JE có reference_name mới cập nhật outstanding_amount hóa đơn — party-tag suông chỉ
    # tạo số dư đối tượng lơ lửng, KHÔNG trừ hóa đơn nào (bẫy đã khiến outstanding đứng yên).
    si_rows = frappe.db.sql(
        """SELECT name, debit_to AS party_account, outstanding_amount AS outstanding
           FROM `tabSales Invoice`
           WHERE company=%(c)s AND customer=%(p)s AND docstatus=1 AND outstanding_amount>0
           ORDER BY due_date ASC, posting_date ASC, name ASC""",
        {"c": company, "p": customer},
        as_dict=True,
    )
    pi_rows = frappe.db.sql(
        """SELECT name, credit_to AS party_account, outstanding_amount AS outstanding
           FROM `tabPurchase Invoice`
           WHERE company=%(c)s AND supplier=%(p)s AND docstatus=1 AND outstanding_amount>0
           ORDER BY due_date ASC, posting_date ASC, name ASC""",
        {"c": company, "p": supplier},
        as_dict=True,
    )

    def _allocate(rows, total):
        """Tiêu thụ dần `total` vào các hóa đơn (cũ nhất trước) → [(name, party_account, alloc)]."""
        out = []
        remaining = flt(total)
        for r in rows:
            if remaining <= 0.005:
                break
            take = min(flt(r["outstanding"]), remaining)
            if take <= 0:
                continue
            out.append((r["name"], r["party_account"], flt(take)))
            remaining -= take
        return out

    pi_alloc = _allocate(pi_rows, amount)  # Nợ 331 giảm phải trả
    si_alloc = _allocate(si_rows, amount)  # Có 131 giảm phải thu
    if not pi_alloc or not si_alloc:
        frappe.throw(_("Không tìm thấy hóa đơn còn nợ để bù trừ."))

    accounts = []
    for name, acc, alloc in pi_alloc:
        row = {
            "account": acc,
            "debit_in_account_currency": alloc,
            "party_type": "Supplier",
            "party": supplier,
            "reference_type": "Purchase Invoice",
            "reference_name": name,
        }
        if default_cc:
            row["cost_center"] = default_cc
        accounts.append(row)
    for name, acc, alloc in si_alloc:
        row = {
            "account": acc,
            "credit_in_account_currency": alloc,
            "party_type": "Customer",
            "party": customer,
            "reference_type": "Sales Invoice",
            "reference_name": name,
        }
        if default_cc:
            row["cost_center"] = default_cc
        accounts.append(row)

    je = frappe.get_doc(
        {
            "doctype": "Journal Entry",
            "voucher_type": "Journal Entry",
            "company": company,
            "posting_date": posting_date or nowdate(),
            "user_remark": _("Bù trừ công nợ 131↔331: KH {0} ↔ NCC {1}").format(customer, supplier),
            "accounts": accounts,
        }
    )
    je.flags.ignore_vn_books_closing = True
    je.insert(ignore_permissions=True)
    je.submit()

    return {
        "journal_entry": je.name,
        "amount": amount,
        "receivable_before": receivable,
        "payable_before": payable,
    }


# ===========================================================================
# TAB 3 — NHẮC NỢ (công nợ phải thu quá hạn)
# ===========================================================================

@frappe.whitelist()
def get_overdue_receivables(company, as_of=None):
    """Công nợ phải thu QUÁ HẠN tính đến ngày ``as_of`` (mặc định hôm nay).

    Lấy Sales Invoice docstatus=1, outstanding_amount > 0, due_date < as_of, nhóm theo
    Khách hàng: tổng outstanding + số hóa đơn + số ngày quá hạn LỚN NHẤT (hóa đơn cũ nhất).

    Returns list [{customer, customer_name, outstanding, invoice_count, max_overdue_days,
    invoices: [{name, posting_date, due_date, outstanding_amount, overdue_days}]}] sắp
    theo outstanding giảm dần. Guard require_accounting_read(company).
    """
    require_accounting_read(company)
    as_of = as_of or nowdate()
    as_of_date = getdate(as_of)

    rows = frappe.db.sql(
        """
        SELECT si.name, si.customer, si.customer_name, si.posting_date,
               si.due_date, si.outstanding_amount
        FROM `tabSales Invoice` si
        WHERE si.company = %(company)s
          AND si.docstatus = 1
          AND si.outstanding_amount > 0
          AND si.due_date IS NOT NULL
          AND si.due_date < %(as_of)s
        ORDER BY si.due_date ASC, si.name ASC
        """,
        {"company": company, "as_of": as_of},
        as_dict=True,
    )

    groups = {}
    order = []
    for r in rows:
        overdue_days = (as_of_date - getdate(r["due_date"])).days
        cust = r["customer"]
        g = groups.get(cust)
        if not g:
            g = {
                "customer": cust,
                "customer_name": r.get("customer_name") or cust,
                "outstanding": 0.0,
                "invoice_count": 0,
                "max_overdue_days": 0,
                "invoices": [],
            }
            groups[cust] = g
            order.append(cust)
        g["outstanding"] = flt(g["outstanding"] + flt(r["outstanding_amount"]))
        g["invoice_count"] += 1
        if overdue_days > g["max_overdue_days"]:
            g["max_overdue_days"] = overdue_days
        g["invoices"].append(
            {
                "name": r["name"],
                "posting_date": r.get("posting_date"),
                "due_date": r.get("due_date"),
                "outstanding_amount": flt(r["outstanding_amount"]),
                "overdue_days": overdue_days,
            }
        )

    result = [groups[c] for c in order]
    result.sort(key=lambda g: g["outstanding"], reverse=True)
    return result
