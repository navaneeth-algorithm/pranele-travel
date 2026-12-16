// Load test for Pranele Travel CRM, for k6 (https://k6.io).
// Run it ONLY against a test site, never a live server that real agencies use.
//
//   k6 run -e BASE_URL=http://crm-test.localhost:8001 \
//          -e CRM_USERS="owner@agency-a.test:pass1,staff@agency-a.test:pass2" \
//          -e CRM_DEAL=CRM-DEAL-2026-00002 k6-script.js
//
// The thresholds below are the targets for a small launch. k6 marks the run
// as failed when one is missed.
import http from "k6/http";
import { check, sleep } from "k6";

// the desk page carries the CSRF token that Frappe wants on every POST
function csrfToken() {
	const page = http.get(`${BASE}/desk/pranele-travel`, { tags: { name: "dashboard" } });
	const m = /csrf_token = "([0-9a-f]+)"/.exec(page.body || "");
	return m ? m[1] : "";
}
let csrf = "";

const BASE = __ENV.BASE_URL || "http://crm-test.localhost:8001";
const USERS = (__ENV.CRM_USERS || "Administrator:admin").split(",").map((p) => p.split(":"));
const DEAL = __ENV.CRM_DEAL || "CRM-DEAL-2026-00002";
const WRITES = (__ENV.CRM_ALLOW_WRITES || "1") === "1";

if (/pranele\.com|kamra/i.test(BASE) && __ENV.CRM_I_KNOW_THIS_IS_LIVE !== "1") {
	throw new Error(`Refusing to load-test ${BASE}: this looks like a live server.`);
}

export const options = {
	scenarios: {
		agency_staff: {
			executor: "ramping-vus",
			exec: "agencyUser",
			stages: [
				{ duration: "2m", target: 20 }, // warm up
				{ duration: "5m", target: 50 }, // expected busy hour
				{ duration: "3m", target: 100 }, // stress: twice the busy hour
				{ duration: "1m", target: 0 },
			],
		},
		public_links: {
			executor: "constant-arrival-rate",
			exec: "publicVisitor",
			rate: 2, // client/supplier page opens per second
			timeUnit: "1s",
			duration: "11m",
			preAllocatedVUs: 10,
		},
	},
	thresholds: {
		http_req_failed: ["rate<0.01"],
		"http_req_duration{name:login}": ["p(95)<1500"],
		"http_req_duration{group:::lists}": ["p(95)<1000"],
		"http_req_duration{name:create quote}": ["p(95)<2000"],
		"http_req_duration{name:public quote}": ["p(95)<800"],
	},
};

const fields = {
	"CRM Lead": '["name","lead_name","status"]',
	"CRM Deal": '["name","status"]',
	"Travel Quote": '["name","title","status"]',
	Trip: '["name","status"]',
};

export function setup() {
	// make one quote up front so the public page has a real token to open
	const [usr, pwd] = USERS[0];
	const jar = http.cookieJar();
	http.post(`${BASE}/api/method/login`, { usr, pwd });
	const token0 = csrfToken();
	const res = http.post(
		`${BASE}/api/resource/Travel Quote`,
		JSON.stringify({ deal: DEAL, title: "LOADTEST", lines: [quoteLine("Standard", 4500)] }),
		{ headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": token0 } }
	);
	const token = res.status === 200 ? res.json("data.client_token") : __ENV.CRM_QUOTE_TOKEN;
	jar.clear(BASE);
	return { token };
}

function quoteLine(option, cost) {
	return {
		option,
		service_type: "Room",
		description: `LOADTEST ${option} room`,
		price_source: "By hand",
		qty: 2,
		unit_cost: cost,
	};
}

export function agencyUser() {
	if (__ITER === 0) {
		const [usr, pwd] = USERS[(__VU - 1) % USERS.length];
		const res = http.post(`${BASE}/api/method/login`, { usr, pwd }, { tags: { name: "login" } });
		check(res, { "login ok": (r) => r.status === 200 });
		csrf = csrfToken();
	}
	const doctypes = Object.keys(fields);
	const doctype = doctypes[Math.floor(Math.random() * doctypes.length)];
	const res = http.get(
		`${BASE}/api/resource/${doctype}?limit_page_length=20&order_by=modified%20desc&fields=${encodeURIComponent(fields[doctype])}`,
		{ tags: { name: `list ${doctype}`, group: "::lists" } }
	);
	check(res, { "list ok": (r) => r.status === 200 });
	sleep(3 + Math.random() * 5);

	if (WRITES && Math.random() < 0.1) {
		const created = http.post(
			`${BASE}/api/resource/Travel Quote`,
			JSON.stringify({
				deal: DEAL,
				title: "LOADTEST",
				lines: [quoteLine("Budget", 3000), quoteLine("Standard", 4500), quoteLine("Premium", 7000)],
			}),
			{
				headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": csrf },
				tags: { name: "create quote" },
			}
		);
		check(created, { "quote created": (r) => r.status === 200 });
		sleep(3);
	}
}

export function publicVisitor(data) {
	if (data.token) {
		const res = http.get(`${BASE}/quote?token=${data.token}`, { tags: { name: "public quote" } });
		check(res, { "quote page ok": (r) => r.status === 200 });
	}
	const wrong = http.get(`${BASE}/quote?token=${"x".repeat(32)}`, { tags: { name: "public wrong token" } });
	check(wrong, { "wrong token shows no quote": (r) => !r.body.includes("LOADTEST") });
}
