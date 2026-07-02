import json

import frappe

no_cache = 1


def get_context(context):
	"""SPA Toka Kế Toán tại /kt — yêu cầu đăng nhập, bơm CSRF token + boot qua jinja."""
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/kt"
		raise frappe.Redirect

	context.csrf_token = frappe.sessions.get_csrf_token()
	context.boot_json = json.dumps(
		{"user": frappe.session.user, "sitename": frappe.local.site}
	)
	return context
