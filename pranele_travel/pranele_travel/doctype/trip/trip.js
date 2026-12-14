// Copyright (c) 2026, Navaneeth B and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trip", {
	refresh(frm) {
		if (frm.is_new()) return;
		add_send_buttons(frm);
		refresh_sent_status(frm);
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
	// frappe.datetime.add_days returns a full timestamp, which the date field misreads,
	// so step through the days as plain YYYY-MM-DD dates
	const day = moment(frm.doc.travel_from, "YYYY-MM-DD");
	const last = moment(frm.doc.travel_to, "YYYY-MM-DD");
	for (let n = 0; n < 60 && !day.isAfter(last, "day"); n++) {
		frm.add_child("itinerary", { day_date: day.format("YYYY-MM-DD") });
		day.add(1, "days");
	}
	frm.refresh_field("itinerary");
	frm.dirty();
}

function add_send_buttons(frm) {
	if (frm.is_new() || frm.doc.status === "Replaced") return;
	const send = (method) =>
		frappe.call({
			method: "pranele_travel.sending." + method,
			args: { doctype: frm.doc.doctype, name: frm.doc.name },
			freeze: method === "send_to_client",
		});
	frm.add_custom_button(
		__("Email to client"),
		() =>
			send("send_to_client").then((r) => {
				frappe.show_alert(
					r.message === "Queued"
						? { message: __("Email queued for the client"), indicator: "blue" }
						: { message: __("Sending failed. Check the email account."), indicator: "red" },
					7,
				);
				frm.reload_doc();
			}),
		__("Send"),
	);
	frm.add_custom_button(
		__("Open in WhatsApp"),
		() => send("whatsapp_link").then((r) => window.open(r.message, "_blank")),
		__("Send"),
	);
}

function refresh_sent_status(frm) {
	if (frm.is_new() || frm.doc.sent_status !== "Queued") return;
	frappe
		.xcall("pranele_travel.sending.refresh_sent_status", { doctype: frm.doc.doctype, name: frm.doc.name })
		.then((status) => {
			if (status && status !== "Queued") frm.reload_doc();
		});
}

frappe.ui.form.on("Trip", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Start from a package"), () =>
			pick_package(
				frm,
				__("The day plan below will be replaced by the package's days."),
				(package_name) =>
					frappe
						.xcall("pranele_travel.packages.fill_trip", {
							trip: frm.doc.name,
							package: package_name,
						})
						.then(() => frm.reload_doc()),
			),
		);
	},
});

function pick_package(frm, note, apply) {
	const dialog = new frappe.ui.Dialog({
		title: __("Pick a package"),
		fields: [
			{
				fieldname: "package",
				fieldtype: "Link",
				options: "Tour Package",
				label: __("Package"),
				reqd: 1,
				get_query: () => ({ filters: { active: 1 } }),
			},
			{ fieldtype: "HTML", options: `<p class="text-muted small">${note}</p>` },
		],
		primary_action_label: __("Use this package"),
		primary_action({ package: package_name }) {
			dialog.hide();
			const go = () => apply(package_name);
			frm.is_dirty() ? frm.save().then(go) : go();
		},
	});
	dialog.show();
}

frappe.ui.form.on("Trip", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.client_link) {
			frm.add_custom_button(
				__("Copy client link"),
				() => frappe.utils.copy_to_clipboard(frm.doc.client_link),
				__("Send"),
			);
		}
		if (frm.doc.itinerary_version) {
			frm.add_custom_button(__("Itinerary versions"), () =>
				frappe.set_route("List", "Itinerary Version", { trip: frm.doc.name }),
			);
			const approved = frm.doc.itinerary_status === "Approved";
			frm.dashboard.add_indicator(
				__("Itinerary v{0}: {1}", [frm.doc.itinerary_version, __(frm.doc.itinerary_status)]),
				approved ? "green" : "orange",
			);
		}
	},
});
