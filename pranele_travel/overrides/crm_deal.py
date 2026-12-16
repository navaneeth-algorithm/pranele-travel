"""The trip request (CRM Deal) list and board show the trip, not a company.

Frappe CRM's default columns are Organization and Annual Revenue, which are empty for families
and individuals. Added to Frappe CRM's own class through the extend_doctype_class hook, so the
CRM's code is not changed. A person who picked their own columns keeps them.
"""

from crm.fcrm.doctype.crm_deal.crm_deal import CRMDeal

COMPANY_COLUMNS = {"organization", "annual_revenue"}
TRIP_COLUMNS = [
	{"label": "Destination", "type": "Data", "key": "destination", "width": "10rem"},
	{"label": "Travel from", "type": "Date", "key": "travel_from", "width": "8rem"},
	{"label": "Travel to", "type": "Date", "key": "travel_to", "width": "8rem"},
]


class TripRequest:
	@staticmethod
	def default_list_data():
		data = CRMDeal.default_list_data()
		columns = [column for column in data["columns"] if column.get("key") not in COMPANY_COLUMNS]
		rows = [row for row in data["rows"] if row not in COMPANY_COLUMNS]
		rows += [column["key"] for column in TRIP_COLUMNS if column["key"] not in rows]
		return {"columns": [*TRIP_COLUMNS, *columns], "rows": rows}

	@staticmethod
	def default_kanban_settings():
		return {
			**CRMDeal.default_kanban_settings(),
			"title_field": "destination",
			"kanban_fields": '["travel_from", "email", "mobile_no", "_assign", "modified"]',
		}
