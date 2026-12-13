"""Make pranele_travel/translations/en.csv: travel words for Frappe CRM screens.

Frappe shows every on-screen text through its translation table, English included.
This script finds the Frappe CRM texts that say lead or deal and writes the travel
wording for them, so Frappe CRM itself is never edited.

Run from the bench folder after updating Frappe CRM:
    python apps/pranele_travel/scripts/make_travel_wording.py apps/crm
"""

import csv
import re
import sys
from pathlib import Path

# Words Sri agreed to review. Order matters: plurals and phrases first.
WORDS = [
	("Lead Name", "Traveller name"),
	("lead name", "traveller name"),
	("Leads", "Enquiries"),
	("leads", "enquiries"),
	("Lead", "Enquiry"),
	("lead", "enquiry"),
	("Deals", "Trip requests"),
	("deals", "trip requests"),
	("Deal", "Trip request"),
	("deal", "trip request"),
]

TEXT = re.compile(r"""\b_{1,2}\(\s*(['"`])((?:(?!\1)[^\\])+)\1""")
WORD = re.compile(r"\b(Leads?|leads?|Deals?|deals?)\b")


def is_title_case(text: str) -> bool:
	words = [w for w in re.findall(r"[A-Za-z]+", text) if len(w) > 3]
	return bool(words) and sum(w[0].isupper() for w in words) * 2 > len(words)


def travel_words(text: str) -> str:
	title = is_title_case(text)
	for old, new in WORDS:
		if title:
			new = new.title() if new[0].isupper() else new
		text = re.sub(rf"\b{old}\b", new, text)
	# "a enquiry" -> "an enquiry"
	return re.sub(r"\b([Aa]) (enquiry|Enquiry)\b", r"\1n \2", text)


def find_texts(crm_path: Path) -> set[str]:
	texts = set()
	for pattern in ("frontend/src/**/*.vue", "frontend/src/**/*.js", "frontend/src/**/*.ts", "crm/**/*.py"):
		for file in crm_path.glob(pattern):
			if "node_modules" in file.parts or "test" in file.name:
				continue
			for match in TEXT.finditer(file.read_text(errors="ignore")):
				text = match.group(2)
				if WORD.search(text) and "{{" not in text and "\n" not in text:
					texts.add(text)
	# Field and doctype labels that the CRM screens show
	for file in crm_path.glob("crm/**/doctype/*/*.json"):
		for match in re.finditer(r'"label": "([^"\\]+)"', file.read_text(errors="ignore")):
			if WORD.search(match.group(1)):
				texts.add(match.group(1))
	return texts


def main(crm_path: str):
	out = Path(__file__).resolve().parent.parent / "pranele_travel" / "translations" / "en.csv"
	rows = sorted((text, travel_words(text)) for text in find_texts(Path(crm_path)))
	with out.open("w", newline="") as f:
		csv.writer(f, lineterminator="\n").writerows(rows)
	print(f"{len(rows)} texts written to {out}")


if __name__ == "__main__":
	main(sys.argv[1] if len(sys.argv) > 1 else "../crm")
