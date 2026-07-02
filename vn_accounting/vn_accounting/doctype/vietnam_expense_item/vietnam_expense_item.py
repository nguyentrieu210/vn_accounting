# Copyright (c) 2026, vn_accounting and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class VietnamExpenseItem(Document):
	def validate(self):
		if self.parent_expense_item and self.parent_expense_item == self.name:
			frappe.throw(_("Khoản mục cha không được trùng với chính nó."))
