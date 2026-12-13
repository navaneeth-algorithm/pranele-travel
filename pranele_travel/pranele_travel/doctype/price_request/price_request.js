// Copyright (c) 2026, Navaneeth B and contributors
// For license information, please see license.txt

frappe.ui.form.on("Price Request", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status !== "Closed" && frm.doc.suppliers.some((r) => r.status === "Not sent")) {
			frm.add_custom_button(__("Send to suppliers"), () => send(frm)).addClass("btn-primary");
		}
		if (frm.doc.status !== "Closed") {
			frm.add_custom_button(__("Add an offer taken by phone"), () =>
				frappe.new_doc("Supplier Offer", { price_request: frm.doc.name, received_via: "Phone" })
			);
		}
		show_offers(frm);
	},
});

function send(frm) {
	frappe.call({
		method: "pranele_travel.price_requests.send_request",
		args: { price_request: frm.doc.name },
		freeze: true,
		callback(r) {
			frm.reload_doc();
			const rows = (r.message || []).map((s) => {
				const how = s.emailed ? __("emailed") : __("no email");
				const wa = s.whatsapp_link
					? ` <a href="${s.whatsapp_link}" target="_blank">${__("Send on WhatsApp")}</a>`
					: "";
				return `<li><b>${frappe.utils.escape_html(s.supplier_name || s.supplier)}</b>: ${how}.${wa}</li>`;
			});
			frappe.msgprint({
				title: __("Price request sent"),
				message: `<ul>${rows.join("")}</ul>`,
				indicator: "green",
			});
		},
	});
}

function show_offers(frm) {
	frappe.call({
		method: "pranele_travel.price_requests.get_comparison",
		args: { price_request: frm.doc.name },
		callback(r) {
			const data = r.message || { offers: [], waiting: [] };
			const fmt = (v) => format_currency(v);
			let html = "";
			if (!data.offers.length) {
				html += `<p class="text-muted">${__("No offers yet.")}</p>`;
			} else {
				html += `<table class="table table-bordered"><thead><tr>
					<th>${__("Supplier")}</th><th>${__("Price")}</th><th>${__("Valid till")}</th>
					<th>${__("Notes")}</th><th>${__("Via")}</th><th></th></tr></thead><tbody>`;
				data.offers.forEach((o, i) => {
					const chosen = o.name === data.chosen_offer;
					const action = chosen
						? `<span class="indicator-pill green">${__("Chosen")}</span>`
						: data.status !== "Closed"
							? `<button class="btn btn-xs btn-default pick-offer" data-offer="${o.name}">${__("Pick")}</button>`
							: "";
					html += `<tr${i === 0 ? ' class="bg-success-subtle"' : ""}>
						<td>${frappe.utils.escape_html(o.supplier_name || o.supplier)}${i === 0 ? ` <small>(${__("cheapest")})</small>` : ""}</td>
						<td>${fmt(o.price)}</td><td>${o.valid_till ? frappe.datetime.str_to_user(o.valid_till) : ""}</td>
						<td>${frappe.utils.escape_html(o.notes || "")}</td><td>${__(o.received_via || "")}</td><td>${action}</td></tr>`;
				});
				html += "</tbody></table>";
			}
			if (data.waiting.length) {
				html += `<p class="text-muted">${__("Not replied")}: ${data.waiting
					.map((w) => `${frappe.utils.escape_html(w.supplier_name || w.supplier)} (${__(w.status)})`)
					.join(", ")}</p>`;
			}
			const wrapper = frm.get_field("comparison_html").$wrapper;
			wrapper.html(html);
			wrapper.find(".pick-offer").on("click", (e) => {
				const offer = $(e.currentTarget).data("offer");
				frappe.confirm(__("Pick this offer? The other suppliers' offers will be marked not chosen."), () =>
					frappe.call({
						method: "pranele_travel.price_requests.pick_offer",
						args: { price_request: frm.doc.name, offer },
						callback: () => frm.reload_doc(),
					})
				);
			});
		},
	});
}
