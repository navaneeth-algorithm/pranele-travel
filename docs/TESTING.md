# Testing Pranele Travel CRM

Three kinds of tests, in the order to run them:

1. **Automated tests**: Python tests in the app. Run on every change.
2. **Manual test cases**: [test-cases.xlsx](test-cases.xlsx). A person works through them on a test site before a release.
3. **Load tests**: [load/](load). Run before launch and after big changes.

Run all of them on a **test site only**, never on a live server that real agencies use. The local site from the [README](../README.md#run-it-on-your-own-machine) is a good test site.

## 1. Automated tests

From the `frappe-bench` folder:

```bash
# all tests of this app
bench --site crm-test.localhost run-tests --app pranele_travel

# one test file
bench --site crm-test.localhost run-tests --module pranele_travel.test_quotes
```

The site needs `allow_tests` set (the setup script does this). The tests make their own agencies, users and records.

## 2. Manual test cases

Open [test-cases.xlsx](test-cases.xlsx). The **How to use** sheet says which accounts to get and how to fill it in.

| Sheet | What it checks |
| --- | --- |
| Test cases | Each feature, from sign-up to trips and traveller updates |
| Agency privacy | One agency never sees another agency's records |
| Security | Private links and tokens, uploads, script in text fields, API access, login |
| Load test | Speed targets, to fill in from a load test run |
| Summary | Counts the results by itself |

Launch rule: every Agency privacy and Security case must pass.

Things the tester needs from the developer:

- The test site's address and the test accounts (Pranele admin, Agency A Owner and Staff, Agency B Owner).
- Emails: on the local site outgoing email is muted, so read them in the Email Queue list (search "Email Queue" in the desk).
- Timed jobs (marked "System" in the sheet) run hourly or daily. To run one now:

  ```bash
  bench --site crm-test.localhost execute pranele_travel.price_requests.mark_no_reply
  ```

  | Job | When | What it does |
  | --- | --- | --- |
  | `pranele_travel.clients.send_id_expiry_reminders` | daily | Tasks for traveller IDs that expire soon |
  | `pranele_travel.price_requests.mark_no_reply` | hourly | Marks suppliers who missed the reply-by time |
  | `pranele_travel.sending.update_queued_statuses` | hourly | Settles the sent status of emails still queued |
  | `pranele_travel.bookings.flag_late_replies` | hourly | Flags late supplier booking replies |
  | `pranele_travel.trip_updates.send_trip_updates` | hourly | Sends trip-start packs and daily plans |

  `send_trip_updates` only sends daily plans from the set hour. To send them now, add `--kwargs "{'any_hour': True}"`.

  The list is under `scheduler_events` in [pranele_travel/hooks.py](../pranele_travel/hooks.py).

## 3. Load tests

Two scripts do the same thing, use whichever tool you have:

- [load/locustfile.py](load/locustfile.py) for [Locust](https://locust.io) (`pip install locust`)
- [load/k6-script.js](load/k6-script.js) for [k6](https://k6.io)

They simulate agency staff (log in, open lists and quotes, sometimes make a quote) and clients or suppliers opening private links. Each quote they make is titled `LOADTEST`, so it is easy to find and delete afterwards. They refuse to run against a host that looks live.

### Before you run

- Make at least 20 test users across a few agencies. Many simulated people on one login cause database lock errors that real use would not.
- Have one trip request (CRM Deal) those users can see, and note its name.
- For a realistic result, run against a production-like server (`bench setup production` with gunicorn and nginx), not `bench start`, which is a development server.

### Settings

| Variable | Meaning | Default |
| --- | --- | --- |
| `CRM_USERS` | `email:password` pairs, comma-separated | `Administrator:admin` |
| `CRM_DEAL` | Trip request the users can see, for new quotes | `CRM-DEAL-2026-00002` |
| `CRM_ALLOW_WRITES` | `1` lets the script make quotes, `0` is read-only | `1` |
| `CRM_QUOTE_TOKEN` | Optional client token of an existing quote | the first quote it makes |
| `BASE_URL` (k6 only) | Site address | `http://crm-test.localhost:8001` |

The local site from the README is on port 8000, so pass that address.

### Run

Locust:

```bash
CRM_USERS="owner@agency-a.test:pass1,staff@agency-a.test:pass2" CRM_DEAL=CRM-DEAL-2026-00002 \
  locust -f docs/load/locustfile.py --host http://crm-test.localhost:8000 \
         --users 50 --spawn-rate 5 --run-time 10m --headless --csv results/run1
```

k6:

```bash
k6 run -e BASE_URL=http://crm-test.localhost:8000 \
       -e CRM_USERS="owner@agency-a.test:pass1,staff@agency-a.test:pass2" \
       -e CRM_DEAL=CRM-DEAL-2026-00002 docs/load/k6-script.js
```

The k6 script ramps to 20, then 50 (busy hour), then 100 (stress) people over 11 minutes, and fails the run if a target is missed.

### Targets for a small launch

About 20 agencies with 2 or 3 staff each:

| Request | p95 target | Errors |
| --- | --- | --- |
| Login | under 1.5 s | under 1% |
| Lists (20 rows) | under 1 s | under 1% |
| Open a quote | under 1 s | under 1% |
| Create a quote | under 2 s | under 1% |
| Dashboard page | under 2.5 s | under 1% |
| Client quote page (public) | under 800 ms | under 0.5% |
| Wrong token page (public) | under 500 ms | never shows data |
| Sign-up page (public) | under 1 s | under 1% |

Write the measured numbers into the **Load test** sheet of [test-cases.xlsx](test-cases.xlsx). During the run, also watch the server's CPU, memory and database connections, and note when errors start.

### Clean up

Delete the quotes titled `LOADTEST` afterwards, for example in the desk list of Travel Quote filtered by title.
