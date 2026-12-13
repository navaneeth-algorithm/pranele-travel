# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from pranele_travel.roles import set_agency_role

AGENCY = "Travel Agency"


class TravelAgency(Document):
	def validate(self):
		self.validate_users()

	def validate_users(self):
		"""A person can work for one agency only, and only once in the list."""
		seen = set()
		for row in self.users:
			if row.user in seen:
				frappe.throw(_("{0} is listed twice").format(row.user))
			seen.add(row.user)

			other = frappe.db.get_value(
				"Agency User",
				{"user": row.user, "parenttype": AGENCY, "parent": ("!=", self.name)},
				"parent",
			)
			if other:
				frappe.throw(_("{0} already works for agency {1}").format(row.user, other))

	def on_update(self):
		self.sync_user_permissions()
		self.sync_roles()

	def sync_roles(self):
		"""Owner or Staff roles for everyone listed; agency roles taken from people removed."""
		before = self.get_doc_before_save()
		for row in self.users:
			set_agency_role(row.user, row.role or "Staff")
		listed = {row.user for row in self.users}
		for row in before.users if before else []:
			if row.user not in listed:
				set_agency_role(row.user, None)

	def on_trash(self):
		for row in self.users:
			set_agency_role(row.user, None)
		for name in frappe.get_all(
			"User Permission", filters={"allow": AGENCY, "for_value": self.name}, pluck="name"
		):
			frappe.delete_doc("User Permission", name, force=True, ignore_permissions=True)

	def sync_user_permissions(self):
		"""Give each listed person a permission for this agency only, and take it away from
		people who were removed. Frappe then hides every other agency's records from them."""
		wanted = {row.user for row in self.users}
		existing = frappe.get_all(
			"User Permission",
			filters={"allow": AGENCY, "for_value": self.name},
			fields=["name", "user"],
		)
		have = set()
		for perm in existing:
			if perm.user in wanted:
				have.add(perm.user)
			else:
				frappe.delete_doc("User Permission", perm.name, force=True, ignore_permissions=True)

		for user in wanted - have:
			frappe.get_doc(
				doctype="User Permission",
				user=user,
				allow=AGENCY,
				for_value=self.name,
				is_default=1,
				apply_to_all_doctypes=1,
			).insert(ignore_permissions=True)
