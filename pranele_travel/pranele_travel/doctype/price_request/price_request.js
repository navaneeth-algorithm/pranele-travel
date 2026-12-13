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
				frappe.new_doc("Supplier Offer", { price_request: frm.doc.name, received_via: "Phone" }),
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
			const sent = r.message || [];
			const rows = sent.map((s, i) => {
				const how = s.emailed ? __("Emailed") : __("Not emailed");
				const wa = s.whatsapp_link
					? ` · <a href="${s.whatsapp_link}" target="_blank">${__("Send on WhatsApp")}</a>`
					: "";
				return `<li style="margin-bottom: 10px">
					<b>${frappe.utils.escape_html(s.supplier_name || s.supplier)}</b>: ${how}${wa}
					${link_row(s.reply_link, i)}</li>`;
			});
			const dialog = frappe.msgprint({
				title: __("Price request sent"),
				message: `<p>${__("Share each supplier's link by email, WhatsApp or any other way. They open it to send their price.")}</p>
					<ul style="padding-left: 18px">${rows.join("")}</ul>`,
				indicator: "green",
			});
			bind_copy(
				dialog.$wrapper,
				sent.map((s) => s.reply_link),
			);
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
			const links = (frm.doc.suppliers || []).filter((row) => row.reply_link);
			if (links.length) {
				html += `<p style="margin-top: 12px"><b>${__("Reply links")}</b></p><ul style="padding-left: 18px">${links
					.map(
						(row, i) =>
							`<li style="margin-bottom: 8px">${frappe.utils.escape_html(
								row.supplier_name || row.supplier,
							)} (${__(row.status)}) ${link_row(row.reply_link, i)}</li>`,
					)
					.join("")}</ul>`;
			}
			if (data.waiting.length) {
				html += `<p class="text-muted">${__("Not replied")}: ${data.waiting
					.map(
						(w) => `${frappe.utils.escape_html(w.supplier_name || w.supplier)} (${__(w.status)})`,
					)
					.join(", ")}</p>`;
			}
			const wrapper = frm.get_field("comparison_html").$wrapper;
			wrapper.html(html);
			bind_copy(
				wrapper,
				links.map((row) => row.reply_link),
			);
			wrapper.find(".pick-offer").on("click", (e) => {
				const offer = $(e.currentTarget).data("offer");
				frappe.confirm(
					__("Pick this offer? The other suppliers' offers will be marked not chosen."),
					() =>
						frappe.call({
							method: "pranele_travel.price_requests.pick_offer",
							args: { price_request: frm.doc.name, offer },
							callback: () => frm.reload_doc(),
						}),
				);
			});
		},
	});
}

function link_row(link, i) {
	if (!link) return "";
	return `<div class="d-flex align-items-center" style="gap: 8px; margin-top: 4px">
		<input class="form-control input-xs" readonly value="${frappe.utils.escape_html(link)}" style="max-width: 420px">
		<button class="btn btn-xs btn-default copy-reply-link" data-index="${i}">${__("Copy link")}</button>
	</div>`;
}

function bind_copy($wrapper, links) {
	$wrapper.find(".copy-reply-link").on("click", (e) => {
		frappe.utils.copy_to_clipboard(links[$(e.currentTarget).data("index")]);
	});
}
