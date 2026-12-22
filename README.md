# Pranele Travel

A Frappe app that adds travel and tour operator features to [Frappe CRM](https://github.com/frappe/crm): trips, suppliers and rates, quotes, day-by-day itineraries, drivers and guides, and invoices.

It is an add-on. It needs Frappe Framework v16 and Frappe CRM, and it does not change their code. Together with [pranele-crm](https://github.com/Shreyova/pranele-crm), our Frappe CRM fork, it makes one app for users: **Pranele CRM**, the travel module of [Pranele](https://github.com/Shreyova/Pranele).

> **Status:** Early stage. The travel CRM MVP (enquiries, quotes with margin, itineraries, supplier booking requests, trips and the client quote page) is built and in testing. Sending documents by WhatsApp is still to come.

## Who it's for

Small tour, travel and taxi operators who take enquiries on WhatsApp, email and phone, and want one place for quotes, itineraries, suppliers and trip updates.

## Run it on your own machine

This gives you a local test site with Frappe 16, Frappe CRM and this app, the same setup we develop and test on. MariaDB and Redis run in Docker, so nothing else on your machine is touched.

### What you need

- Linux or WSL2 (Ubuntu 24.04 is what we use), Docker, git and curl
- These packages:

  ```bash
  sudo apt install -y build-essential pkg-config libmariadb-dev mariadb-client cron
  ```

- An entry so the site name opens locally (needed once):

  ```bash
  echo "127.0.0.1 crm-test.localhost" | sudo tee -a /etc/hosts
  ```

The setup script installs the rest itself: Python 3.14 (through [uv](https://docs.astral.sh/uv/)), the `bench` tool, Node 24 and yarn.

### Set up (10 to 20 minutes, once)

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/Shreyova/pranele-travel.git pranele_travel
mkdir frappe-crm-local && cd frappe-crm-local
bash ../pranele_travel/docs/setup-crm-local.sh
```

The script:

1. Starts MariaDB 11.8 on port 3307 and Redis 7 on port 6380 in Docker (containers `crm-mariadb` and `crm-redis`, root password `root`).
2. Installs Python 3.14, `bench`, Node 24 and yarn.
3. Makes a Frappe 16 bench in `frappe-bench/`.
4. Gets Frappe CRM (`main`) and links your `pranele_travel` clone into `apps/`, so switching branches in your clone is what the site runs.
5. Makes the site `crm-test.localhost` with both apps, developer mode on, tests allowed and outgoing email muted.

It is safe to run again: it reuses the containers and the bench, and remakes the site from scratch.

### Start it

```bash
cd ~/projects/frappe-crm-local/frappe-bench
bench start
```

Open <http://crm-test.localhost:8000/crm> and log in as `Administrator` with password `admin`. People see one app, Pranele CRM: the travel screens (quotes, trips, suppliers and the rest) are in the menu under the Pranele name at the top of the CRM's sidebar. The travel dashboard is at <http://crm-test.localhost:8000/desk/pranele-travel>.

After you pull new code or switch branches, run this in `frappe-bench/` to update the database and the assets:

```bash
bench --site crm-test.localhost migrate
bench build --app pranele_travel
```

After a reboot, start the database again with `docker start crm-mariadb crm-redis`.

### Run the tests

```bash
cd ~/projects/frappe-crm-local/frappe-bench
bench --site crm-test.localhost run-tests --app pranele_travel
```

The manual test cases, the security checks and the load tests are described in [docs/TESTING.md](docs/TESTING.md).

### Demo data

For a demo or a demo video, on a test site only. It makes a family enquiry to Coorg, a trip request with a supplier's taxi offer and a quote with Budget, Standard and Premium options, four suppliers with rate contracts and a tour package, in an agency called Pranele Demo Travels:

```bash
bench --site crm-test.localhost execute pranele_travel.setup.demo.make_demo
# or in an agency of your own:
bench --site crm-test.localhost execute pranele_travel.setup.demo.make_demo --kwargs "{'agency': 'My Agency'}"
# remove it all again (everything tagged Demo):
bench --site crm-test.localhost execute pranele_travel.setup.demo.remove_demo
```

Without a terminal (Frappe Cloud), a System Manager can run the same from the browser console on any desk page: `frappe.call({method: "pranele_travel.setup.demo.make_demo", type: "POST"})`, and `remove_demo` the same way.

## Install on an existing bench

If you already have a Frappe 16 bench:

```bash
cd frappe-bench
bench get-app crm --branch main
bench get-app https://github.com/Shreyova/pranele-travel --branch main
bench --site your-site install-app crm
bench --site your-site install-app pranele_travel
bench --site your-site migrate
```

This installs upstream Frappe CRM. For the Pranele branding and agency menus, install the CRM from [Shreyova/pranele-crm](https://github.com/Shreyova/pranele-crm) (branch `pranele`) instead.

On Frappe Cloud, add the CRM and this repo to the bench, deploy, then install both apps on the site.

## Development

This app uses `pre-commit` for formatting and linting (ruff, eslint, prettier, pyupgrade):

```bash
cd apps/pranele_travel
pre-commit install
```

## Docs

| File | What it is |
| --- | --- |
| [docs/setup-crm-local.sh](docs/setup-crm-local.sh) | The local setup script above |
| [docs/TESTING.md](docs/TESTING.md) | Test plan: automated tests, manual test cases, load tests |
| [docs/test-cases.xlsx](docs/test-cases.xlsx) | Manual test cases: features, agency privacy, security, load targets |
| [docs/load/](docs/load) | Load test scripts for Locust and k6 |

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first, and follow the [code of conduct](CODE_OF_CONDUCT.md). Never post real traveller, agency or payment data in an issue.

## Security

Please report security problems privately, not in a public issue. See [SECURITY.md](SECURITY.md).

## Built on

- [Frappe CRM](https://github.com/frappe/crm)
- [Frappe Framework](https://github.com/frappe/frappe)

Pranele is an independent project with its own name and brand, and is not affiliated with or endorsed by Frappe.

## License

MIT. See [license.txt](license.txt).

## About

Pranele is built by [Shreyova](https://shreyova.com), from Western Ghats, Karnataka. We build open, fair technology for small-town India.
