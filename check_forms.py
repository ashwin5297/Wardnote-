"""Exercise synthetic hospital layouts locally. Uses only core dependencies."""
from itertools import product

from src import ai
from src.scrubber import Scrubber
from src.ui import inspect_record


NAMES = ("Patient name", "नाम", "मरीज का नाम", "患者姓名", "اسم المريض", "Nom du patient")
PERSON = ("syntheticgiven", "syntheticfamily")
IDS = {
    "MRN": "SYN-881", "NHS number": "123 456 7890", "CPF": "111.222.333-00",
    "Aadhaar": "0000 0000 0000", "ABHA": "00-1111-2222-3333", "PAN": "ABCDE0000F",
    "NHI": "SYN4567", "UHID": "SYN-888",
}
GAPS = (" ", "\n  ", "\r\n\r\n", "\n" * 4)
COLUMNS = (" ", ", ", "\t", " | ", "\n")
CLINICAL = ("Drug name: metformin", "Dose: 500 mg", "No adverse reactions were reported.")


def main():
    scrubber = Scrubber()
    cases = product(NAMES, IDS.items(), GAPS, COLUMNS)
    tested = 0
    for name, (label, value), gap, column in cases:
        tested += 1
        source = (f"{name}:{gap}{' '.join(PERSON)}{column}{label}:{gap}{value}{column}"
                  + "\n".join(CLINICAL))
        row = inspect_record({"text": source}, scrubber)
        failure = f"Check synthetic layout {tested} in check_forms.py"
        if not row["candidate"]:
            raise RuntimeError(failure + " (unexpected block)")
        candidate = row["candidate"]["conversations"][1]["content"]
        known = [[kind, text] for _, text, kind in row["parts"]]
        preview = ai.check(row["clean"], known, scrubber, b"synthetic").get("preview", "")
        for text in (row["clean"], candidate, preview):
            if any(term in text for term in (*PERSON, value)):
                raise RuntimeError(failure + " (identifier retained)")
            if not all(field in text for field in CLINICAL):
                raise RuntimeError(failure + " (clinical field missing)")
    print(f"PASS {tested} synthetic layouts, training candidates and local AI previews")


if __name__ == "__main__":
    main()
