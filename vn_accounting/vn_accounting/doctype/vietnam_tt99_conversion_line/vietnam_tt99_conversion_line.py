# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Dòng chuyển đổi số dư TT200 → TT99 (child table của Vietnam TT99 Conversion).

Toàn bộ logic nghiệp vụ nằm ở parent (vietnam_tt99_conversion.py).
"""

from frappe.model.document import Document


class VietnamTT99ConversionLine(Document):
	pass
