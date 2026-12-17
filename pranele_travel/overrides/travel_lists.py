"""Default list columns for the travel doctypes' pages inside Frappe CRM.

The Pranele CRM fork shows the travel doctypes (quotes, trips, suppliers, ...) on CRM's own list
pages. CRM asks the doctype's class for its default columns (`default_list_data`), so each travel
doctype gets one here through the extend_doctype_class hook: its title, the fields marked "In List
View", then Last Modified. A person who picked their own columns keeps them.
"""

import frappe

# The travel doctypes that have a list page in the Pranele CRM app.
TRAVEL_LIST_DOCTYPES = (
	"Price Request",
	"Travel Quote",
	"Tour Package",
	"Trip",
	"Booking Request",
	"Trip Issue",
	"Travel Supplier",
	"Rate Contract",
	"Travel Agency",
	"Agency Application",
)
WIDTHS = {"Date": "8rem", "Datetime": "10rem", "Currency": "9rem", "Int": "6rem", "Check": "6rem"}


def list_columns(doctype: str) -> dict:
	"""CRM's `default_list_data` for `doctype`: {"columns": [...], "rows": [...]}."""
	meta = frappe.get_meta(doctype)
	fields = [field for field in meta.fields if field.in_list_view and not field.hidden]
	title = meta.get_field(meta.title_field) if meta.title_field else None
	if title and title not in fields:
		fields.insert(0, title)

	columns = []
	if not title:
		columns.append({"label": "ID", "type": "Data", "key": "name", "width": "10rem"})
	for field in fields:
		columns.append(
			{
				"label": field.label,
				"type": field.fieldtype,
				"key": field.fieldname,
				"options": field.options,
				"width": WIDTHS.get(field.fieldtype, "12rem"),
			}
		)
	columns.append({"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"})

	rows = ["name", *(column["key"] for column in columns if column["key"] != "name")]
	return {"columns": columns, "rows": list(dict.fromkeys(rows))}


def _list_mixin(doctype: str) -> type:
	return type(
		doctype.replace(" ", "") + "List",
		(),
		{"default_list_data": staticmethod(lambda: list_columns(doctype))},
	)


# One mixin per doctype, named for extend_doctype_class in hooks.py: PriceRequestList, ...
for _doctype in TRAVEL_LIST_DOCTYPES:
	_mixin = _list_mixin(_doctype)
	globals()[_mixin.__name__] = _mixin
