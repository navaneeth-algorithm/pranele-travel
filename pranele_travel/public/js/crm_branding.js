// Pranele name on the Frappe CRM screens (/crm) where the CRM writes "Frappe CRM" without
// a translatable word, such as the getting-started panel's "Welcome to Frappe CRM".
// Added to the CRM page by pranele_travel.branding_web; Frappe CRM itself is not changed.
(function () {
	const BRAND = "Pranele";
	const WORDS = [
		["Welcome to Frappe CRM", "Welcome to " + BRAND],
		["Frappe CRM", BRAND],
	];

	function rename(node) {
		// a text node can be removed before the observer runs, leaving no parent
		if (!node || !node.nodeType) return;
		const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
		let text;
		while ((text = walker.nextNode())) {
			const value = text.nodeValue;
			if (!value || value.indexOf("Frappe CRM") === -1) continue;
			let next = value;
			for (const [from, to] of WORDS) next = next.split(from).join(to);
			if (next !== value) text.nodeValue = next;
		}
	}

	function start() {
		rename(document.body);
		new MutationObserver((changes) => {
			for (const change of changes) {
				if (change.type === "characterData") rename(change.target.parentNode || document.body);
				for (const added of change.addedNodes) {
					if (added.nodeType === 1 || added.nodeType === 3)
						rename(added.nodeType === 3 ? added.parentNode : added);
				}
			}
		}).observe(document.body, { childList: true, subtree: true, characterData: true });
	}

	if (document.body) start();
	else document.addEventListener("DOMContentLoaded", start);
})();
