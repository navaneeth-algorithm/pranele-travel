"""Enquiry and trip request screens for a client who is a person, not a company.

Frappe CRM's own screens are made for selling to companies: they ask for the organisation, its
website, revenue, employees, industry and social pages. Most travel clients are families and
individuals (Sri), so the screens keep the person and the trip, and the company is one optional
field, "Family / Company": a family name such as "Balekumeri family", or a company for a
corporate trip. Frappe CRM's code is not changed, only its screen layouts.

The layouts are cut down once (after install, or by a patch on sites that had the app already),
so fields an admin adds back later stay.
"""

import json

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

COMPANY_LABEL = "Family / Company"
COMPANY_HELP = "The client's family, such as Balekumeri family, or their company for a corporate trip"
CLIENT_DOCTYPES = ("CRM Lead", "CRM Deal")
LAYOUT_TYPES = ("Quick Entry", "Side Panel", "Data Fields")

# Company details nobody fills in for a family holiday. `organization`, the company itself, stays.
COMPANY_FIELDS = {
	"organization_name",
	"website",
	"territory",
	"industry",
	"annual_revenue",
	"no_of_employees",
	"company_description",
	"job_title",
	"linkedin",
	"twitter",
	"facebook",
}
# Frappe CRM's own sections about the company. The Create Trip request form switches between
# them ("Choose Existing Organization"); a section with another name keeps the form plain.
ORGANIZATION_SECTIONS = {"organization_section", "organization_details_section"}
COMPANY_SECTION = {
	"name": "company_section",
	"label": COMPANY_LABEL,
	"columns": [{"name": "column_company", "fields": ["organization"]}],
}
RENAMED_SECTIONS = {"Organization Details": "Details"}


def setup_company_label():
	"""The company field reads "Family / Company" and is never required. Sri: the account is
	usually a family, and several people of one family book trips over the years."""
	for doctype in CLIENT_DOCTYPES:
		make_property_setter(
			doctype, "organization", "label", COMPANY_LABEL, "Data", validate_fields_for_doctype=False
		)
		make_property_setter(doctype, "organization", "reqd", "0", "Check", validate_fields_for_doctype=False)
		make_property_setter(
			doctype, "organization", "description", COMPANY_HELP, "Text", validate_fields_for_doctype=False
		)


def simplify_client_forms():
	setup_company_label()
	for doctype in CLIENT_DOCTYPES:
		for layout_type in LAYOUT_TYPES:
			name = f"{doctype}-{layout_type}"
			if not frappe.db.exists("CRM Fields Layout", name):
				continue
			doc = frappe.get_doc("CRM Fields Layout", name)
			layout = json.loads(doc.layout or "[]")
			new_layout = simplify_layout(layout, is_deal_form=(name == "CRM Deal-Quick Entry"))
			if new_layout != layout:
				doc.layout = json.dumps(new_layout)
				doc.save(ignore_permissions=True)


def simplify_layout(layout: list, is_deal_form: bool = False) -> list:
	"""The layout without company details. Works on both shapes Frappe CRM uses: a list of
	sections, or a list of tabs that hold sections."""
	if layout and "sections" in layout[0]:
		return [{**tab, "sections": simplify_sections(tab["sections"], is_deal_form)} for tab in layout]
	return simplify_sections(layout, is_deal_form)


def simplify_sections(sections: list, is_deal_form: bool) -> list:
	result = []
	had_organization = False
	for section in sections:
		if is_deal_form and section.get("name") in ORGANIZATION_SECTIONS:
			had_organization = True
			continue
		if "columns" not in section:
			# a section that is not a list of fields, such as the contacts box
			result.append(section)
			continue
		columns = [
			{**column, "fields": [f for f in column.get("fields", []) if f not in COMPANY_FIELDS]}
			for column in section["columns"]
		]
		if not any(column["fields"] for column in columns):
			continue
		# a column left empty would leave a gap in the form
		columns = [column for column in columns if column["fields"]]
		section = {**section, "columns": columns}
		if section.get("label") in RENAMED_SECTIONS:
			section["label"] = RENAMED_SECTIONS[section["label"]]
		result.append(section)
	if had_organization:
		# one plain, optional Company field after the person, instead of the switch between an
		# existing and a new organisation at the top of the form
		names = [section.get("name") for section in result]
		at = names.index("deal_section") if "deal_section" in names else len(result)
		result.insert(at, json.loads(json.dumps(COMPANY_SECTION)))
	return result
