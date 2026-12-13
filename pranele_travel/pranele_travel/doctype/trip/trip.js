// Copyright (c) 2026, Navaneeth B and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trip", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Download itinerary PDF"), () => {
			const args = new URLSearchParams({
				doctype: "Trip",
				name: frm.doc.name,
				format: "Pranele Itinerary",
				no_letterhead: 1,
			});
			window.open("/api/method/frappe.utils.print_format.download_pdf?" + args.toString());
		});
		if (frm.doc.travel_from && frm.doc.travel_to && !(frm.doc.itinerary || []).length) {
			frm.add_custom_button(__("Add a row for each day"), () => add_days(frm));
		}
	},
});

function add_days(frm) {
	let day = frm.doc.travel_from;
	while (day <= frm.doc.travel_to) {
		frm.add_child("itinerary", { day_date: day });
		day = frappe.datetime.add_days(day, 1);
	}
	frm.refresh_field("itinerary");
	frm.dirty();
}
