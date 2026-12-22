# Contributing to Pranele Travel

Thank you for helping. Developers, designers, translators and people who run hotels, farms or travel businesses are all welcome. Please follow our [code of conduct](CODE_OF_CONDUCT.md).

## Before you start

- Look for an existing issue, or open one, so we can agree on the change before you write code.
- Security problems go through [SECURITY.md](SECURITY.md), never a public issue.
- Never commit secrets, `.env` files or real customer data.

## Set up

Follow [Run it on your own machine](README.md#run-it-on-your-own-machine) in the README. It builds a local Frappe 16 bench with Frappe CRM and this app. Then run `pre-commit install` in `apps/pranele_travel`.

## Workflow

1. Fork [Shreyova/pranele-travel](https://github.com/Shreyova/pranele-travel) and clone your fork.
2. Branch from `main` with a short prefix and a kebab-case name:

   | Prefix | Use for |
   | --- | --- |
   | `feat/` | a new feature |
   | `fix/` | a bug fix |
   | `docs/` | documentation only |
   | `chore/` | tooling, dependencies, clean-up |
   | `sync/upstream-YYYY-MM-DD` | bringing in upstream changes (maintainers) |

3. Commit with [Conventional Commits](https://www.conventionalcommits.org/): `feat: add homestay mode`, `fix: keep guest files private`. Add `!` for a breaking change.
4. Open a pull request from your fork into `Shreyova/pranele-travel:main`. Fill in the template, link the issue with `Closes #N`, and add before and after screenshots for any screen you changed.
5. A maintainer reviews and merges. Keep one concern per pull request and the diff small, with no reformatting of code you did not need to touch.

## Tests

Run the app's tests before you open a pull request:

```bash
bench --site crm-test.localhost run-tests --app pranele_travel
```

Add a test with every fix or feature. If you change `public/css/pranele_desk.bundle.css`, run `bench build --app pranele_travel`.

## Licence

By contributing, you agree that your work is released under this repository's licence (see the LICENSE or license.txt file).
