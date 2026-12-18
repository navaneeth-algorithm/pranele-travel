"""The quote's buttons on its page inside Pranele CRM (/crm/quotes/<name>).

The same actions the desk form has: save as a new version, mark sent or accepted, email the
client or open WhatsApp, copy the client link, add a package, open the trip request. They are a
CRM page controller (a `class TravelQuote` CRM Form Script), shown in the quote page's header by
the pranele-crm fork.
"""

import frappe

QUOTE_SCRIPT = "Pranele: quote page buttons"
QUOTE_JS = """// Show the server's reason (for example "the client has not agreed to messages") instead of
// failing silently.
function praneleError(e, toast) {
	const text = (e?.messages || []).filter(Boolean).join(" ") || e?.message || __("Something went wrong")
	toast.error(String(text).replace(/<[^>]*>/g, ""))
}

class TravelQuote {
	onLoad() {
		const doc = this.doc
		if (doc.__islocal || !doc.name) return
		const QUOTE = "pranele_travel.pranele_travel.doctype.travel_quote.travel_quote."
		// load the page again, so its buttons and tables follow the new state
		const reload = () => window.location.reload()
		const open = (name) => router.push({ name: "Quote", params: { name } })

		if (doc.deal) {
			this.actions.push({
				label: __("Open trip request"),
				onClick: () => router.push({ name: "Deal", params: { dealId: doc.deal } }),
			})
		}
		if (doc.status === "Replaced") {
			if (doc.replaced_by) {
				this.actions.push({
					label: __("Open the newer version"),
					onClick: () => open(doc.replaced_by),
				})
			}
			return
		}

		this.actions.push({
			label: __("Save as new version"),
			onClick: async () => {
				const name = await call(QUOTE + "new_version", { quote: doc.name })
				toast.success(__("Version {0} is ready", [(doc.version || 1) + 1]))
				open(name)
			},
		})

		const send = []
		send.push({
			label: __("Email to client"),
			icon: "mail",
			onClick: async () => {
				let status
				try {
					status = await call("pranele_travel.sending.send_to_client", {
						doctype: "Travel Quote",
						name: doc.name,
					})
				} catch (e) {
					return praneleError(e, toast)
				}
				if (status === "Queued") toast.success(__("Email queued for the client"))
				else toast.error(__("Sending failed. Check the email account."))
				reload()
			},
		})
		send.push({
			label: __("Open in WhatsApp"),
			icon: "message-circle",
			onClick: async () => {
				try {
					const link = await call("pranele_travel.sending.whatsapp_link", {
						doctype: "Travel Quote",
						name: doc.name,
					})
					window.open(link, "_blank")
				} catch (e) {
					praneleError(e, toast)
				}
			},
		})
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
		this.actions.push({ group: __("Send"), buttonLabel: __("Send"), variant: "solid", items: send })

		const status = []
		const mark = async (to) => {
			await call(QUOTE + "set_status", { quote: doc.name, status: to })
			toast.success(__("Marked {0}", [__(to).toLowerCase()]))
			reload()
		}
		if (doc.status === "Draft") status.push({ label: __("Mark as sent"), onClick: () => mark("Sent") })
		if (["Draft", "Sent"].includes(doc.status)) {
			status.push({ label: __("Mark as accepted"), onClick: () => mark("Accepted") })
		}
		if (status.length) this.actions.push({ group: __("Status"), buttonLabel: __("Status"), items: status })

		if (doc.status === "Draft") {
			this.actions.push({
				label: __("Add a package"),
				onClick: async () => {
					const data = await formDialog({
						title: __("Add a package"),
						fields: [
							{
								fieldname: "package",
								fieldtype: "Link",
								options: "Tour Package",
								label: __("Package"),
								reqd: 1,
							},
						],
						submitLabel: __("Add to quote"),
					})
					if (!data?.package) return
					const result = await call("pranele_travel.packages.fill_quote", {
						quote: doc.name,
						package: data.package,
					})
					if (result?.to_price?.length) {
						toast.warning(__("No contract rate for: {0}. Type these prices by hand.", [result.to_price.join(", ")]))
					}
					reload()
				},
			})
		}
	}
}
"""


def setup_quote_page():
	"""Put the quote's buttons on its page in Pranele CRM; kept up to date on every migrate."""
	if frappe.db.exists("CRM Form Script", QUOTE_SCRIPT):
		frappe.db.set_value("CRM Form Script", QUOTE_SCRIPT, {"script": QUOTE_JS, "enabled": 1})
		return
	frappe.get_doc(
		doctype="CRM Form Script",
		name=QUOTE_SCRIPT,
		dt="Travel Quote",
		view="Form",
		enabled=1,
		script=QUOTE_JS,
	).insert(ignore_permissions=True)
