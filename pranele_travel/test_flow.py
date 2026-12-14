import frappe
from frappe.flow import ToolContext

from pranele_travel import flow
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user


class TestFlowTravelAgent(QuoteTestCase):
	def call(self, tool, **kwargs):
		ctx = ToolContext(session_id="test", agent="pranele_travel/Pranele Travel", user=frappe.session.user)
		return tool(**kwargs, ctx=ctx)

	def test_agent_needs_a_model_and_has_the_travel_tools(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Flow Model", {"enabled": 1}, "enabled", 0)
		self.assertEqual(flow.get_agents(), [])
		frappe.get_doc(
			{
				"doctype": "Flow Model",
				"title": "Pranele Test Model",
				"model_id": "openai/gpt-4o",
				"enabled": 1,
			}
		).insert()
		# switching on a model makes the agent at once
		self.assertEqual(len(flow.get_agents()), 1)
		doc = frappe.get_doc("Flow Agent", flow.AGENT_NAME)
		tools = {row.tool for row in doc.tools}
		self.assertIn("pranele_travel/create_quote", tools)
		self.assertIn("frappe/read_screen", tools)
		self.assertEqual(
			frappe.db.get_value("Flow Tool", "pranele_travel/create_quote", "requires_confirmation"), 1
		)
		self.assertEqual(
			frappe.db.get_value("Flow Tool", "pranele_travel/trip_request_summary", "requires_confirmation"),
			0,
		)

	def test_create_quote_and_summary(self):
		# staff see only the trip requests given to them; the owner sees them all
		frappe.set_user(self.owner)
		package = frappe.get_doc(
			doctype="Tour Package",
			package_name="Coorg weekend",
			destination="Coorg",
			price_per_person=5000,
			days=[{"title": "Arrive"}, {"title": "Leave"}],
		).insert()
		# found by destination or by name, also when switched off
		self.assertEqual([p.name for p in self.call(flow.find_packages, search="coorg")], [package.name])
		self.assertEqual([p.name for p in self.call(flow.find_packages, search="Weekend")], [package.name])
		self.assertEqual(self.call(flow.find_packages, search="Kerala"), [])
		package.db_set("active", 0)
		self.assertEqual([p.active for p in self.call(flow.find_packages)], [0])
		package.db_set("active", 1)
		result = self.call(flow.create_quote, deal=self.deal.name, package=package.name)
		# 2 adults and 2 children at 5000 each
		self.assertEqual(result["options"]["Standard"]["price"], 20000)
		summary = self.call(flow.trip_request_summary, deal=self.deal.name)
		self.assertEqual(summary["destination"], "Coorg")
		self.assertEqual([q["quote"] for q in summary["quotes"]], [result["quote"]])
		self.assertEqual(summary["quotes"][0]["travel_from"], "2027-01-10")
		message = self.call(flow.client_message, quote=result["quote"])
		self.assertNotIn("cost", message["options"]["Standard"])

	def test_contract_rate_and_follow_ups(self):
		frappe.set_user(self.staff)
		rate = self.call(flow.contract_rate, supplier=self.hotel, service_type="Room", date="2027-01-10")
		self.assertEqual((rate["found"], rate["rate"]), (True, 4500))
		follow = self.call(flow.follow_ups)
		self.assertIn("price_requests_waiting", follow)

	def test_ask_suppliers(self):
		# staff see only the trip requests given to them; the owner sees them all
		frappe.set_user(self.owner)
		result = self.call(
			flow.ask_suppliers,
			deal=self.deal.name,
			service_type="Room",
			details="2 Deluxe rooms, breakfast",
			suppliers=[self.hotel],
		)
		request = frappe.get_doc("Price Request", result["price_request"])
		self.assertEqual((request.status, request.deal), ("Waiting for offers", self.deal.name))
		self.assertEqual(len(result["sent"]), 1)

	def test_other_agency_sees_nothing(self):
		frappe.set_user("Administrator")
		other = make_user("staff.fl2@example.com")
		make_agency("Flow Agency 2", make_user("owner.fl2@example.com"), other)
		frappe.set_user(other)
		with self.assertRaises(frappe.PermissionError):
			self.call(flow.trip_request_summary, deal=self.deal.name)
		with self.assertRaises(frappe.PermissionError):
			self.call(flow.contract_rate, supplier=self.hotel, service_type="Room", date="2027-01-10")
		with self.assertRaises(frappe.PermissionError):
			self.call(flow.create_quote, deal=self.deal.name)
