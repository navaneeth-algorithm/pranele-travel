from unittest.mock import patch

import frappe

from pranele_travel.sending import send_to_client, update_sent_status, whatsapp_link
from pranele_travel.test_quotes import QuoteTestCase


class TestSending(QuoteTestCase):
	def make_client(self, consent=1):
		frappe.set_user("Administrator")
		client = frappe.get_doc(
			doctype="Contact",
			first_name="Munchi",
			email_ids=[{"email_id": "munchi@example.com", "is_primary": 1}],
			phone_nos=[{"phone": "+91 98450 12345", "is_primary_mobile_no": 1}],
			consent_messages=consent,
			agency=self.agency,
		).insert(ignore_permissions=True)
		frappe.set_user(self.staff)
		return client.name

	def test_quote_emailed_with_pdf(self):
		quote = self.quote(self.family_lines(), client=self.make_client(), valid_till="2027-01-05")
		# PDF making needs a browser this test site lacks; the print itself is tested below
		pdf = {"fname": f"{quote.name}.pdf", "fcontent": b"%PDF"}
		with (
			patch("pranele_travel.sending.frappe.sendmail") as sendmail,
			patch("pranele_travel.sending.frappe.attach_print", return_value=pdf) as attach_print,
		):
			self.assertEqual(send_to_client("Travel Quote", quote.name), "Queued")
		self.assertEqual(attach_print.call_args.kwargs["print_format"], "Pranele Quote")
		kwargs = sendmail.call_args.kwargs
		self.assertEqual(kwargs["recipients"], ["munchi@example.com"])
		self.assertIn("Your trip quote", kwargs["subject"])
		self.assertIn(quote.client_link, kwargs["message"])
		attachment = kwargs["attachments"][0]
		self.assertTrue(attachment["fname"].endswith(".pdf"))
		quote.reload()
		# only queued so far: the quote stays Draft
		self.assertEqual((quote.sent_status, quote.status), ("Queued", "Draft"))
		queue = self.queue_email(quote.name, "Not Sent")
		self.assertEqual(update_sent_status("Travel Quote", quote.name), "Queued")
		queue.db_set("status", "Sent")
		self.assertEqual(update_sent_status("Travel Quote", quote.name), "Sent")
		quote.reload()
		self.assertEqual((quote.sent_status, quote.status), ("Sent", "Sent"))

	def queue_email(self, name, status):
		return frappe.get_doc(
			doctype="Email Queue",
			reference_doctype="Travel Quote",
			reference_name=name,
			status=status,
			message="test",
			sender="agency@example.com",
		).insert(ignore_permissions=True)

	def test_email_error_shows_failed(self):
		quote = self.quote(self.family_lines(), client=self.make_client())
		pdf = {"fname": f"{quote.name}.pdf", "fcontent": b"%PDF"}
		with (
			patch("pranele_travel.sending.frappe.sendmail"),
			patch("pranele_travel.sending.frappe.attach_print", return_value=pdf),
		):
			send_to_client("Travel Quote", quote.name)
		self.queue_email(quote.name, "Error")
		self.assertEqual(update_sent_status("Travel Quote", quote.name), "Failed")
		self.assertEqual(frappe.db.get_value("Travel Quote", quote.name, "status"), "Draft")

	def test_failed_send_is_shown(self):
		quote = self.quote(self.family_lines(), client=self.make_client())
		with patch("pranele_travel.sending.frappe.sendmail", side_effect=frappe.OutgoingEmailError):
			self.assertEqual(send_to_client("Travel Quote", quote.name), "Failed")
		quote.reload()
		self.assertEqual((quote.sent_status, quote.status), ("Failed", "Draft"))

	def test_no_consent_blocks_sending(self):
		quote = self.quote(self.family_lines(), client=self.make_client(consent=0))
		with patch("pranele_travel.sending.frappe.sendmail") as sendmail:
			with self.assertRaisesRegex(frappe.ValidationError, "not agreed"):
				send_to_client("Travel Quote", quote.name)
			with self.assertRaises(frappe.ValidationError):
				whatsapp_link("Travel Quote", quote.name)
		sendmail.assert_not_called()

	def test_whatsapp_link(self):
		quote = self.quote(self.family_lines(), client=self.make_client())
		link = whatsapp_link("Travel Quote", quote.name)
		self.assertTrue(link.startswith("https://wa.me/919845012345?text="))
		self.assertIn(quote.client_token, link)

	def test_quote_pdf_shows_prices_not_costs(self):
		quote = self.quote(self.family_lines(), client=self.make_client())
		html = frappe.get_print("Travel Quote", quote.name, "Pranele Quote", no_letterhead=1)
		self.assertIn("28,560", html)
		self.assertIn("7,140", html)
		self.assertNotIn("25,500", html)
		self.assertIn("Local guide", html)

	def test_quote_pdf_shows_standard_beside_premium(self):
		lines = self.family_lines()
		lines[2]["option"] = "Premium"
		quote = self.quote(lines, client=self.make_client())
		self.assertEqual(quote.options_in_use(), ["Standard", "Premium"])
		html = frappe.get_print("Travel Quote", quote.name, "Pranele Quote", no_letterhead=1)
		self.assertIn("Standard", html)
		self.assertIn("Premium", html)
		self.assertIn(frappe.format(quote.standard_sell, "Currency"), html)
		self.assertIn(frappe.format(quote.premium_sell, "Currency"), html)
		self.assertNotEqual(quote.standard_sell, quote.premium_sell)
