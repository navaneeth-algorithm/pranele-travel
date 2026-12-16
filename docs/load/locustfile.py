"""Load test for Pranele Travel CRM.

Run it ONLY against a test site, never a live server that real agencies use.

Two kinds of simulated people:
- AgencyUser: logs in, opens lists, opens a quote, sometimes makes a quote.
- PublicVisitor: a client or supplier opening a private link (no login).

Settings come from environment variables:
  CRM_USERS   comma-separated email:password pairs, one per simulated agency user
              (default: Administrator:admin, the local test site only)
  CRM_DEAL    a trip request (CRM Deal) that the users can see, for new quotes
              (default: CRM-DEAL-2026-00002)
  CRM_QUOTE_TOKEN  optional client token of an existing quote, for the public page.
              When empty, the script uses the token of the first quote it makes.
  CRM_ALLOW_WRITES  "1" (default) lets the script make quotes. "0" makes it read-only.

Every quote it makes has the title "LOADTEST", so it is easy to find and delete later.

Example:
  locust -f locustfile.py --host http://crm-test.localhost:8001 \
         --users 50 --spawn-rate 5 --run-time 10m --headless --csv results/run1
"""

import itertools
import os
import random
import re
import time

from locust import HttpUser, between, events, task

USERS = [
	tuple(pair.split(":", 1))
	for pair in os.environ.get("CRM_USERS", "Administrator:admin").split(",")
	if ":" in pair
]
DEAL = os.environ.get("CRM_DEAL", "CRM-DEAL-2026-00002")
ALLOW_WRITES = os.environ.get("CRM_ALLOW_WRITES", "1") == "1"
LIVE_HOST_WORDS = ("pranele.com", "kamra")

_user_cycle = itertools.cycle(USERS)
shared = {"quote_token": os.environ.get("CRM_QUOTE_TOKEN", ""), "quote_names": []}


@events.test_start.add_listener
def refuse_live_host(environment, **kwargs):
	host = (environment.host or "").lower()
	if any(word in host for word in LIVE_HOST_WORDS) and os.environ.get("CRM_I_KNOW_THIS_IS_LIVE") != "1":
		raise SystemExit(f"Refusing to load-test {host}: this looks like a live server.")


class AgencyUser(HttpUser):
	"""A travel agent at work: lists, a quote, sometimes a new quote."""

	weight = 4
	wait_time = between(3, 8)  # thinking time between clicks, like a real person

	def on_start(self):
		self.email, password = next(_user_cycle)
		# Frappe can hit a database deadlock when the SAME user logs in many times in one
		# second, so a failed login is retried once. Real agencies log in with different users.
		for attempt in range(2):
			with self.client.post(
				"/api/method/login",
				data={"usr": self.email, "pwd": password},
				name="login",
				catch_response=True,
			) as response:
				if response.status_code == 200:
					break
				if attempt == 0:
					response.failure(f"login failed for {self.email}: {response.status_code} (retrying)")
					time.sleep(random.uniform(0.5, 2))
				else:
					response.failure(f"login failed for {self.email}: {response.status_code}")
		# the desk page carries the CSRF token that Frappe wants on every POST
		page = self.client.get("/desk/pranele-travel", name="page: dashboard")
		match = re.search(r'csrf_token = "([0-9a-f]+)"', page.text or "")
		if match:
			self.client.headers["X-Frappe-CSRF-Token"] = match.group(1)

	def get_list(self, doctype, fields, name):
		self.client.get(
			f"/api/resource/{doctype}",
			params={"fields": fields, "limit_page_length": 20, "order_by": "modified desc"},
			name=name,
		)

	@task(4)
	def enquiry_list(self):
		self.get_list("CRM Lead", '["name","lead_name","status","modified"]', "list: enquiries")

	@task(3)
	def trip_request_list(self):
		self.get_list("CRM Deal", '["name","status","modified"]', "list: trip requests")

	@task(3)
	def quote_list(self):
		self.get_list("Travel Quote", '["name","title","status","modified"]', "list: quotes")

	@task(2)
	def trip_list(self):
		self.get_list("Trip", '["name","status","modified"]', "list: trips")

	@task(2)
	def open_quote(self):
		names = shared["quote_names"]
		if not names:
			response = self.client.get(
				"/api/resource/Travel Quote", params={"limit_page_length": 5}, name="list: quotes"
			)
			if response.ok:
				names.extend(row["name"] for row in response.json().get("data", []))
		if names:
			self.client.get(f"/api/resource/Travel Quote/{random.choice(names)}", name="open: quote")

	@task(1)
	def dashboard(self):
		self.client.get("/desk/pranele-travel", name="page: dashboard")

	@task(1)
	def create_quote(self):
		if not ALLOW_WRITES:
			return
		lines = [
			{
				"option": option,
				"service_type": "Room",
				"description": f"LOADTEST {option} room",
				"price_source": "By hand",
				"qty": 2,
				"unit_cost": cost,
			}
			for option, cost in (("Budget", 3000), ("Standard", 4500), ("Premium", 7000))
		]
		with self.client.post(
			"/api/resource/Travel Quote",
			json={"deal": DEAL, "title": "LOADTEST", "lines": lines},
			name="create: quote",
			catch_response=True,
		) as response:
			if response.status_code != 200:
				response.failure(f"{response.status_code}: {response.text[:200]}")
				return
			data = response.json().get("data", {})
			shared["quote_names"].append(data.get("name"))
			if not shared["quote_token"] and data.get("client_token"):
				shared["quote_token"] = data["client_token"]


class PublicVisitor(HttpUser):
	"""A client or supplier who opens a private link. No login."""

	weight = 1
	wait_time = between(5, 15)

	@task(3)
	def client_quote_page(self):
		token = shared["quote_token"]
		if token:
			self.client.get(f"/quote?token={token}", name="public: client quote")

	@task(1)
	def bad_token(self):
		# a wrong token must be cheap and must show no data
		with self.client.get(
			"/quote?token=" + "x" * 32, name="public: wrong token", catch_response=True
		) as response:
			if "LOADTEST" in response.text:
				response.failure("a wrong token showed a quote")

	@task(1)
	def signup_page(self):
		self.client.get("/agency-signup", name="public: sign-up page")
