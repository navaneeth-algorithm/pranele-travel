# Pranele Travel

A Frappe app that adds travel and tour operator features to [Frappe CRM](https://github.com/frappe/crm): trips, suppliers and rates, quotes, day-by-day itineraries, drivers and guides, and invoices.

It is an add-on. It needs Frappe Framework v16 and Frappe CRM, and it does not change their code.

## Status

Early skeleton. Features are being added.

## Install

```bash
cd frappe-bench
bench get-app crm --branch main
bench get-app https://github.com/navaneeth-algorithm/pranele_travel --branch main
bench --site your-site install-app crm
bench --site your-site install-app pranele_travel
```

On Frappe Cloud, add `crm` and this repo to the bench, deploy, then install both apps on the site.

## Development

This app uses `pre-commit` for formatting and linting (ruff, eslint, prettier, pyupgrade):

```bash
cd apps/pranele_travel
pre-commit install
```

## License

MIT
