# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Dòng kiểm đếm tiền mặt theo mệnh giá (child của Vietnam Cash Count).

Không có logic riêng — thành tiền (amount = denomination * quantity) được tính ở
document cha trong validate() để tổng hợp counted_amount nhất quán một chỗ.
"""

from frappe.model.document import Document


class VietnamCashCountDenomination(Document):
	pass
