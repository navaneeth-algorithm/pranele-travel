import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.setup.pipeline import (
	CRM_DEFAULT_DEAL_STATUSES,
	CRM_DEFAULT_LOST_REASONS,
	DEAL_STATUSES,
	LOST_REASONS,
	setup_pipeline,
)


def make_deal(**kwargs):
	deal = frappe.get_doc(doctype="CRM Deal", **kwargs).insert(ignore_permissions=True)
	deal.reload()  # Frappe CRM updates the deal again after insert
	return deal


class TestDealStages(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_pipeline()

	def tearDown(self):
		frappe.db.rollback()

	def test_stages_in_order(self):
		stages = frappe.get_all("CRM Deal Status", order_by="position asc", pluck="name")
		self.assertEqual(stages, list(DEAL_STATUSES))
		for name in CRM_DEFAULT_DEAL_STATUSES:
			self.assertFalse(frappe.db.exists("CRM Deal Status", name))

	def test_lost_reasons(self):
		reasons = set(frappe.get_all("CRM Lost Reason", pluck="name"))
		self.assertTrue(set(LOST_REASONS) <= reasons)
		self.assertFalse(reasons & set(CRM_DEFAULT_LOST_REASONS))

	def test_new_deal_starts_as_new(self):
		self.assertEqual(make_deal().status, "New")

	def test_deal_moves_through_each_stage(self):
		deal = make_deal()
		for stage in ("Quoted", "Negotiating", "Won"):
			deal.status = stage
			deal.save(ignore_permissions=True)
			self.assertEqual(frappe.db.get_value("CRM Deal", deal.name, "status"), stage)
		self.assertTrue(deal.closed_date)

	def test_lost_needs_a_reason(self):
		deal = make_deal()
		deal.status = "Lost"
		with self.assertRaises(frappe.ValidationError):
			deal.save(ignore_permissions=True)
		deal.reload()
		deal.status = "Lost"
		deal.lost_reason = "Price too high"
		deal.save(ignore_permissions=True)

	def test_other_needs_a_note(self):
		deal = make_deal()
		deal.status = "Lost"
		deal.lost_reason = "Other"
		with self.assertRaises(frappe.ValidationError):
			deal.save(ignore_permissions=True)
		deal.reload()
		deal.update({"status": "Lost", "lost_reason": "Other", "lost_notes": "Family emergency"})
		deal.save(ignore_permissions=True)

	def test_defaults_in_use_are_kept(self):
		frappe.get_doc(
			doctype="CRM Deal Status", deal_status="Qualification", type="Open", position=9
		).insert(ignore_permissions=True)
		deal = make_deal(status="Qualification")
		setup_pipeline()
		self.assertTrue(frappe.db.exists("CRM Deal Status", "Qualification"))
		self.assertEqual(frappe.db.get_value("CRM Deal", deal.name, "status"), "Qualification")
