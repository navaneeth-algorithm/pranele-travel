// Inactive suppliers are kept but hidden until the filter is removed.
frappe.listview_settings["Travel Supplier"] = {
	add_fields: ["active", "supplier_type"],
	filters: [["active", "=", 1]],
	get_indicator(doc) {
		return doc.active ? [__("Active"), "green", "active,=,1"] : [__("Inactive"), "gray", "active,=,0"];
	},
};
