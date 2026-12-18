"""The buttons of the trip, booking request and price request pages inside Pranele CRM.

The same actions the desk forms have, as CRM page controllers (CRM Form Scripts with a class
named after the doctype), so the agent never has to leave /crm for them:

- Trip: send to the client (email, WhatsApp, client link, trip-start pack, today's plan),
  download the itinerary PDF, add a row for each day, start from a package, request a booking
  from a supplier, see the trip's booking requests with how many are confirmed, add a concern.
- Booking request: send it to the supplier, copy the supplier's reply link, open the trip.
- Agency application: the Pranele admin approves or rejects it.
- Agency: the owner adds, re-roles and removes the people who work for it.
- Price request: send it to the suppliers, add an offer taken by phone, pick an offer, and a
  table of the offers received with each supplier's reply link.
"""

import frappe

SEND_ACTIONS_JS = """
function praneleSend(doc, toast, call, reload) {
	return [
		{
			label: __("Email to client"),
			icon: "mail",
			onClick: async () => {
				let status
				try {
					status = await call("pranele_travel.sending.send_to_client", { doctype: doc.doctype, name: doc.name })
				} catch (e) {
					return praneleError(e, toast)
				}
				if (status === "Queued") toast.success(__("Email queued for the client"))
				else toast.error(__("Sending failed. Check the email account."))
				reload()
			},
		},
		{
			label: __("Open in WhatsApp"),
			icon: "message-circle",
			onClick: async () => {
				try {
					const link = await call("pranele_travel.sending.whatsapp_link", { doctype: doc.doctype, name: doc.name })
					window.open(link, "_blank")
				} catch (e) {
					praneleError(e, toast)
				}
			},
		},
	]
}

// Show the server's reason (for example "the client has not agreed to messages") instead of
// failing silently.
function praneleError(e, toast) {
	const text = (e?.messages || []).filter(Boolean).join(" ") || e?.message || __("Something went wrong")
	toast.error(String(text).replace(/<[^>]*>/g, ""))
}

function praneleEscape(text) {
	return String(text ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";")
}

function praneleMoney(value) {
	const currency = window.sysdefaults?.currency || "INR"
	try {
		return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(value || 0)
	} catch (e) {
		return currency + " " + Number(value || 0).toFixed(2)
	}
}

function praneleBookingSent(r, toast) {
	if (r.whatsapp_link) window.open(r.whatsapp_link, "_blank")
	if (r.emailed) toast.success(__("Booking request emailed to {0}", [r.supplier_name]))
	else if (r.whatsapp_link) toast.info(__("Opened WhatsApp for {0}", [r.supplier_name]))
	else toast.warning(__("{0} has no email or WhatsApp. Copy the reply link and share it.", [r.supplier_name]))
}
"""

TRIP_SCRIPT = "Pranele: trip page buttons"
TRIP_JS = (
	SEND_ACTIONS_JS
	+ """
class Trip {
	async onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		// load the page again, so its buttons and tables follow the new state
		const reload = () => window.location.reload()
		const saveFirst = async () => {
			if (this._originalDocumentContext?.isDirty) await this._originalDocumentContext.save.submit()
		}

		if (doc.deal) {
			this.actions.push({
				label: __("Open trip request"),
				onClick: () => router.push({ name: "Deal", params: { dealId: doc.deal } }),
			})
		}

		const send = praneleSend(doc, toast, call, reload)
		if (doc.client_link) {
			send.push({
				label: __("Copy client link"),
				icon: "link",
				onClick: async () => {
					await navigator.clipboard.writeText(doc.client_link)
					toast.success(__("Client link copied"))
				},
			})
		}
		if (doc.client && !["Completed", "Cancelled"].includes(doc.status)) {
			const now = async (kind) => {
				let message
				try {
					message = await call("pranele_travel.trip_updates.send_now", { trip: doc.name, kind })
				} catch (e) {
					return praneleError(e, toast)
				}
				if (message.status === "Failed") toast.error(__("Could not send. Check the client's email and the email account."))
				else toast.success(__("{0} sent to the client", [__(kind)]))
			}
			send.push({ label: __("Send trip-start pack now"), icon: "send", onClick: () => now("Trip-start pack") })
			const today = new Date().toISOString().slice(0, 10)
			if (doc.travel_from && doc.travel_from <= today && today <= (doc.travel_to || doc.travel_from)) {
				send.push({ label: __("Send today's plan now"), icon: "sun", onClick: () => now("Daily plan") })
			}
		}
		send.push({
			label: __("See messages sent"),
			icon: "inbox",
			onClick: async () => {
				const rows = await call("pranele_travel.trip_updates.messages_for_trip", { trip: doc.name })
				let html = '<div class="text-base text-ink-gray-8">'
				if (!rows.length) html += "<p>" + __("Nothing has been sent to the client for this trip yet.") + "</p>"
				else {
					html += '<table class="w-full text-left"><thead><tr class="text-ink-gray-5">' +
						[__("Sent"), __("What"), __("By"), __("To"), __("Status")].map((h) => '<th class="pb-2 pr-3 font-normal">' + h + "</th>").join("") +
						"</tr></thead><tbody>"
					for (const m of rows) {
						html += '<tr class="border-t">' +
							[String(m.creation || "").slice(0, 16), __(m.kind || ""), __(m.channel || ""), m.recipient || "", __(m.status || "")]
								.map((v) => '<td class="py-2 pr-3">' + praneleEscape(v) + "</td>").join("") + "</tr>"
					}
					html += "</tbody></table>"
				}
				await formDialog({
					title: __("Messages sent"),
					fields: [{ fieldname: "messages_html", fieldtype: "HTML", options: html + "</div>" }],
					submitLabel: __("Close"),
				})
			},
		})
		send.push({
			label: __("Download itinerary PDF"),
			icon: "download",
			onClick: () => {
				const args = new URLSearchParams({ doctype: "Trip", name: doc.name, format: "Pranele Itinerary", no_letterhead: 1 })
				window.open("/api/method/frappe.utils.print_format.download_pdf?" + args.toString())
			},
		})
		this.actions.push({ group: __("Send"), buttonLabel: __("Send"), variant: "solid", items: send })

		const plan = [
			{
				label: __("Start from a package"),
				icon: "package",
				onClick: async () => {
					const data = await formDialog({
						title: __("Pick a package"),
						fields: [{ fieldname: "package", fieldtype: "Link", options: "Tour Package", label: __("Package"), reqd: 1 }],
						submitLabel: __("Use this package"),
					})
					if (!data?.package) return
					await saveFirst()
					await call("pranele_travel.packages.fill_trip", { trip: doc.name, package: data.package })
					toast.success(__("Day plan filled from the package"))
					reload()
				},
			},
		]
		if (doc.travel_from && doc.travel_to && !(doc.itinerary || []).length) {
			plan.push({
				label: __("Add a row for each day"),
				icon: "calendar",
				onClick: () => {
					const rows = this.doc.itinerary || (this.doc.itinerary = [])
					const day = new Date(doc.travel_from + "T00:00:00Z")
					const last = new Date(doc.travel_to + "T00:00:00Z")
					for (let n = 0; n < 60 && day <= last; n++) {
						rows.push({
							name: "new-" + Math.random().toString(36).slice(2, 12),
							__islocal: true,
							idx: rows.length + 1,
							doctype: "Itinerary Day",
							parentfield: "itinerary",
							parenttype: "Trip",
							day_date: day.toISOString().slice(0, 10),
						})
						day.setUTCDate(day.getUTCDate() + 1)
					}
					toast.success(__("Added the days. Fill them in and save."))
				},
			})
		}
		plan.push({
			label: __("Itinerary versions"),
			icon: "clock",
			onClick: async () => {
				const rows = await call("pranele_travel.itineraries.versions_for_trip", { trip: doc.name })
				let html = '<div class="text-base text-ink-gray-8">'
				if (!rows.length) html += "<p>" + __("No itinerary versions yet. One is kept each time the day plan is saved.") + "</p>"
				for (const v of rows) {
					html += '<div class="mb-4 border-b pb-3"><p class="font-semibold">' + __("Version {0}", [v.version]) + " · " +
						praneleEscape(__(v.status)) + ' <span class="text-ink-gray-5">' + praneleEscape(String(v.creation || "").slice(0, 16)) + "</span></p>"
					html += '<p class="whitespace-pre-line mt-1">' + praneleEscape(v.changes || "") + "</p>"
					if (v.suppliers_to_tell?.length) {
						html += '<p class="mt-1 text-ink-gray-6">' + __("Suppliers to tell") + ": " +
							v.suppliers_to_tell.map((s) => praneleEscape(s.supplier_name) + " (" + praneleEscape(s.day_date) + ")").join(", ") + "</p>"
					}
					html += "</div>"
				}
				await formDialog({
					title: __("Itinerary versions"),
					fields: [{ fieldname: "versions_html", fieldtype: "HTML", options: html + "</div>" }],
					submitLabel: __("Close"),
				})
			},
		})
		this.actions.push({ group: __("Day plan"), buttonLabel: __("Day plan"), items: plan })

		const bookings = await call("pranele_travel.bookings.bookings_for_trip", { trip: doc.name })
		const confirmed = bookings.filter((r) => r.status === "Confirmed").length
		const late = bookings.filter((r) => r.status === "Requested" && r.late).length
		const suppliers = [
			{
				label: __("Request booking"),
				icon: "send",
				onClick: async () => {
					const data = await formDialog({
						title: __("Request booking"),
						doctype: "Booking Request",
						fieldnames: ["supplier", "service_type", "quantity", "date_from", "date_to", "details"],
						defaults: { date_from: doc.travel_from, date_to: doc.travel_to, quantity: 1, service_type: "Room" },
						required: ["supplier", "service_type", "date_from"],
						submitLabel: __("Send request"),
					})
					if (!data?.supplier) return
					await saveFirst()
					const r = await call("pranele_travel.bookings.request_booking", {
						trip: doc.name,
						supplier: data.supplier,
						service_type: data.service_type,
						date_from: data.date_from,
						date_to: data.date_to,
						quantity: data.quantity,
						details: data.details,
					})
					praneleBookingSent(r, toast)
					reload()
				},
			},
			{
				label: bookings.length
					? __("Booking requests: {0} of {1} confirmed", [confirmed, bookings.length]) + (late ? ", " + __("{0} late", [late]) : "")
					: __("Booking requests"),
				icon: "list",
				onClick: () => router.push({ path: "/booking-requests", query: { trip: doc.name } }),
			},
		]
		this.actions.push({ group: __("Suppliers"), buttonLabel: __("Suppliers"), items: suppliers })

		this.actions.push({
			label: __("Add a concern"),
			onClick: () => router.push({ path: "/concerns", query: { new: "1", trip: doc.name } }),
		})
	}
}
"""
)

BOOKING_SCRIPT = "Pranele: booking request page buttons"
BOOKING_JS = (
	SEND_ACTIONS_JS
	+ """
class BookingRequest {
	onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		if (doc.trip) {
			this.actions.push({
				label: __("Open trip"),
				onClick: () => router.push({ name: "Trip", params: { name: doc.trip } }),
			})
		}
		if (doc.status !== "Requested") return
		if (doc.late) toast.warning(__("No reply by {0}. Please call the supplier.", [doc.reply_by]))
		this.actions.push({
			label: __("Send to supplier"),
			variant: "solid",
			onClick: async () => {
				const r = await call("pranele_travel.bookings.send_booking_request", { booking_request: doc.name })
				praneleBookingSent(r, toast)
			},
		})
		if (doc.reply_link) {
			this.actions.push({
				label: __("Copy reply link"),
				onClick: async () => {
					await navigator.clipboard.writeText(doc.reply_link)
					toast.success(__("Reply link copied"))
				},
			})
		}
	}
}
"""
)

PRICE_REQUEST_SCRIPT = "Pranele: price request page buttons"
PRICE_REQUEST_JS = (
	SEND_ACTIONS_JS
	+ """
class PriceRequest {
	async onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		// load the page again, so its buttons and tables follow the new state
		const reload = () => window.location.reload()
		if (doc.deal) {
			this.actions.push({
				label: __("Open trip request"),
				onClick: () => router.push({ name: "Deal", params: { dealId: doc.deal } }),
			})
		}
		const data = await call("pranele_travel.price_requests.get_comparison", { price_request: doc.name })
		this.showOffers(data)
		if (doc.status === "Closed") return

		if ((doc.suppliers || []).some((r) => r.status === "Not sent")) {
			this.actions.push({
				label: __("Send to suppliers"),
				variant: "solid",
				onClick: async () => {
					const sent = await call("pranele_travel.price_requests.send_request", { price_request: doc.name })
					const emailed = sent.filter((s) => s.emailed).length
					toast.success(__("Sent to {0} suppliers, {1} by email. Their reply links are under Offers.", [sent.length, emailed]))
					sent.filter((s) => !s.emailed && s.whatsapp_link).forEach((s) => window.open(s.whatsapp_link, "_blank"))
					reload()
				},
			})
		}
		const offers = data.offers || []
		const items = [
			{
				label: __("Add an offer taken by phone"),
				icon: "phone",
				onClick: async () => {
					const offer = await formDialog({
						title: __("Add an offer taken by phone"),
						doctype: "Supplier Offer",
						fieldnames: ["supplier", "price", "valid_till", "notes"],
						required: ["supplier", "price"],
						submitLabel: __("Add offer"),
					})
					if (!offer?.supplier) return
					await call("frappe.client.insert", {
						doc: { doctype: "Supplier Offer", price_request: doc.name, received_via: "Phone", ...offer },
					})
					toast.success(__("Offer added"))
					reload()
				},
			},
		]
		if (offers.length) {
			items.push({
				label: __("Pick an offer"),
				icon: "check",
				onClick: async () => {
					const choice = await formDialog({
						title: __("Pick an offer"),
						fields: [
							{
								fieldname: "offer",
								fieldtype: "Select",
								label: __("Offer"),
								reqd: 1,
								options: offers.map((o) => ({ label: (o.supplier_name || o.supplier) + ": " + praneleMoney(o.price), value: o.name })),
								description: __("The other suppliers' offers will be marked not chosen."),
							},
						],
						defaults: { offer: offers[0].name },
						submitLabel: __("Pick this offer"),
					})
					if (!choice?.offer) return
					await call("pranele_travel.price_requests.pick_offer", { price_request: doc.name, offer: choice.offer })
					toast.success(__("Offer picked"))
					reload()
				},
			})
		}
		this.actions.push({ group: __("Offers"), buttonLabel: __("Offers"), items })
	}

	showOffers(data) {
		const offers = data.offers || []
		let html = '<div class="text-base">'
		if (!offers.length) {
			html += '<p class="text-ink-gray-5">' + __("No offers yet.") + "</p>"
		} else {
			html += '<table class="w-full"><thead><tr class="text-left text-ink-gray-6">' +
				[__("Supplier"), __("Price"), __("Valid till"), __("Notes"), __("Via"), ""].map((h) => '<th class="py-1.5 pr-4 font-medium">' + h + "</th>").join("") +
				"</tr></thead><tbody>"
			offers.forEach((o, i) => {
				const chosen = o.name === data.chosen_offer
				html += '<tr class="border-t' + (i === 0 ? " bg-surface-green-1" : "") + '">' +
					'<td class="py-1.5 pr-4">' + praneleEscape(o.supplier_name || o.supplier) + (i === 0 ? ' <span class="text-ink-gray-5">(' + __("cheapest") + ")</span>" : "") + "</td>" +
					'<td class="py-1.5 pr-4">' + praneleMoney(o.price) + "</td>" +
					'<td class="py-1.5 pr-4">' + praneleEscape(o.valid_till || "") + "</td>" +
					'<td class="py-1.5 pr-4">' + praneleEscape(o.notes || "") + "</td>" +
					'<td class="py-1.5 pr-4">' + praneleEscape(__(o.received_via || "")) + "</td>" +
					'<td class="py-1.5 font-semibold text-ink-green-3">' + (chosen ? __("Chosen") : "") + "</td></tr>"
			})
			html += "</tbody></table>"
		}
		const links = (this.doc.suppliers || []).filter((r) => r.reply_link)
		if (links.length) {
			html += '<div class="mt-3 font-medium">' + __("Reply links") + '</div><ul class="mt-1 space-y-1">' +
				links.map((r) =>
					"<li>" + praneleEscape(r.supplier_name || r.supplier) + " (" + praneleEscape(__(r.status)) + '): <a class="underline select-all" href="' +
					praneleEscape(r.reply_link) + '" target="_blank">' + praneleEscape(r.reply_link) + "</a></li>"
				).join("") + "</ul>"
		}
		if ((data.waiting || []).length) {
			html += '<p class="mt-3 text-ink-gray-5">' + __("Not replied") + ": " +
				data.waiting.map((w) => praneleEscape(w.supplier_name || w.supplier) + " (" + praneleEscape(__(w.status)) + ")").join(", ") + "</p>"
		}
		this.setFieldHtml("comparison_html", html + "</div>")
	}
}
"""
)

AGENCY_SCRIPT = "Pranele: agency page people"
AGENCY_JS = """
class TravelAgency {
	async onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		const me = await call("frappe.auth.get_logged_user")
		const people = doc.users || []
		const isOwner = people.some((r) => r.user === me && r.role === "Owner")
		const isAdmin = me === "Administrator" || (await call("frappe.client.get_value", {
			doctype: "Has Role", filters: { parent: me, role: "System Manager", parenttype: "User" }, fieldname: "role",
		}).catch(() => null))?.role
		if (!isOwner && !isAdmin) return
		const reload = () => window.location.reload()
		const praneleRoles = [{ label: __("Staff"), value: "Staff" }, { label: __("Owner"), value: "Owner" }]
		const run = async (method, args, done) => {
			try {
				await call(method, Object.assign({ agency: doc.name }, args))
				toast.success(done)
				reload()
			} catch (e) {
				toast.error(e?.messages?.[0] || e?.message || __("Could not save the change"))
			}
		}
		const pickPerson = (title, extra) => formDialog({
			title,
			fields: [
				{ fieldname: "user", fieldtype: "Select", label: __("Person"), reqd: 1,
				  options: people.map((r) => ({ label: (r.full_name || r.user) + " (" + __(r.role || "Staff") + ")", value: r.user })) },
			].concat(extra || []),
			defaults: { user: people[0]?.user },
			submitLabel: title,
		})
		const items = [
			{
				label: __("Add a person"),
				icon: "user-plus",
				onClick: async () => {
					const data = await formDialog({
						title: __("Add a person to {0}", [doc.agency_name || doc.name]),
						fields: [
							{ fieldname: "full_name", fieldtype: "Data", label: __("Full name"), reqd: 1 },
							{ fieldname: "email", fieldtype: "Data", options: "Email", label: __("Email"), reqd: 1 },
							{ fieldname: "role", fieldtype: "Select", label: __("Role"), options: praneleRoles, reqd: 1 },
						],
						defaults: { role: "Staff" },
						submitLabel: __("Add"),
					})
					if (!data?.email) return
					await run("pranele_travel.agency_people.add_person", data, __("{0} added. They will get an email to set their password.", [data.full_name]))
				},
			},
		]
		if (people.length) {
			items.push({
				label: __("Change a person's role"),
				icon: "shield",
				onClick: async () => {
					const data = await pickPerson(__("Change role"), [
						{ fieldname: "role", fieldtype: "Select", label: __("New role"), options: praneleRoles, reqd: 1 },
					])
					if (!data?.user) return
					await run("pranele_travel.agency_people.change_role", data, __("Role changed"))
				},
			})
			items.push({
				label: __("Remove a person"),
				icon: "user-minus",
				onClick: async () => {
					const data = await pickPerson(__("Remove"))
					if (!data?.user) return
					await run("pranele_travel.agency_people.remove_person", { user: data.user }, __("Removed. Their login is turned off."))
				},
			})
		}
		this.actions.push({ group: __("People"), buttonLabel: __("People"), items })
	}
}
"""

APPLICATION_SCRIPT = "Pranele: agency application review"
APPLICATION_JS = """
class AgencyApplication {
	async onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		if (doc.travel_agency) {
			this.actions.push({
				label: __("Open agency"),
				onClick: () => router.push({ name: "Agency", params: { name: doc.travel_agency } }),
			})
		}
		if (doc.status !== "Pending") return
		const reload = () => window.location.reload()
		const failed = (e) => toast.error(String((e?.messages || []).join(" ") || e?.message || __("Could not save")).replace(/<[^>]*>/g, ""))
		this.actions.push({
			label: __("Reject"),
			onClick: async () => {
				const data = await formDialog({
					title: __("Reject {0}", [doc.agency_name]),
					fields: [{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason (emailed to the applicant)"), reqd: 1 }],
					submitLabel: __("Reject"),
				})
				if (!data?.reason) return
				try {
					await call("pranele_travel.agency_signup.reject", { application: doc.name, reason: data.reason })
					toast.success(__("Rejected. The applicant was emailed the reason."))
					reload()
				} catch (e) {
					failed(e)
				}
			},
		})
		this.actions.push({
			label: __("Approve"),
			variant: "solid",
			variant: "solid",
			onClick: async () => {
				try {
					const agency = await call("pranele_travel.agency_signup.approve", { application: doc.name })
					toast.success(__("Approved. {0} is set up and the owner was emailed a link to set a password.", [agency]))
					router.push({ name: "Agency", params: { name: agency } })
				} catch (e) {
					failed(e)
				}
			},
		})
	}
}
"""

PAGE_SCRIPTS = {
	TRIP_SCRIPT: ("Trip", TRIP_JS),
	BOOKING_SCRIPT: ("Booking Request", BOOKING_JS),
	PRICE_REQUEST_SCRIPT: ("Price Request", PRICE_REQUEST_JS),
	AGENCY_SCRIPT: ("Travel Agency", AGENCY_JS),
	APPLICATION_SCRIPT: ("Agency Application", APPLICATION_JS),
}


def setup_crm_pages():
	"""Put the buttons on the trip, booking request and price request pages in Pranele CRM.

	Kept up to date on every migrate.
	"""
	for name, (doctype, script) in PAGE_SCRIPTS.items():
		if frappe.db.exists("CRM Form Script", name):
			frappe.db.set_value("CRM Form Script", name, {"script": script, "enabled": 1})
			continue
		frappe.get_doc(
			doctype="CRM Form Script",
			name=name,
			dt=doctype,
			view="Form",
			enabled=1,
			script=script,
		).insert(ignore_permissions=True)
