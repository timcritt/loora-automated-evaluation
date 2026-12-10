import csv
import re
from pathlib import Path


DATA_DIR = Path("data/wi-locness")
OUTPUT_FILE = "loora_grammar_questions_all.csv"

MIN_WORDS = 4
MAX_WORDS = 20
MAX_EDITS = 2


def parse_edit(line):
    parts = line.split("|||")

    span = parts[0].split()

    start = int(span[1])
    end = int(span[2])

    return {
        "start": start,
        "end": end,
        "error_type": parts[1],
        "correction": parts[2],
        "annotator": parts[-1].strip(),
    }


def apply_edits(sentence, edits):
    tokens = sentence.split()

    for edit in sorted(
        edits,
        key=lambda e: e["start"],
        reverse=True,
    ):
        replacement = (
            edit["correction"].split()
            if edit["correction"]
            else []
        )

        tokens[
            edit["start"]:edit["end"]
        ] = replacement

    return " ".join(tokens)


def clean_tokenization(text):
    """
    Convert corpus-style tokenisation into more natural English.

    Examples:
        did n't -> didn't
        job ?   -> job?
        I 'm    -> I'm
    """

    text = text.strip()

    replacements = {
        " n't": "n't",
        " 's": "'s",
        " 're": "'re",
        " 've": "'ve",
        " 'll": "'ll",
        " 'd": "'d",
        " 'm": "'m",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    text = re.sub(
        r"\s+([?.!,;:])",
        r"\1",
        text,
    )

    text = re.sub(
        r"([\(\[\{])\s+",
        r"\1",
        text,
    )

    text = re.sub(
        r"\s+([\)\]\}])",
        r"\1",
        text,
    )

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    return text.strip()


def parse_m2_file(path):
    text = path.read_text(
        encoding="utf-8",
    )

    blocks = text.strip().split("\n\n")

    for block in blocks:
        lines = [
            line.strip()
            for line in block.splitlines()
            if line.strip()
        ]

        if not lines:
            continue

        if not lines[0].startswith("S "):
            continue

        source = lines[0][2:]

        annotation_lines = [
            line
            for line in lines[1:]
            if line.startswith("A ")
        ]

        edits = [
            parse_edit(line)
            for line in annotation_lines
        ]

        # Use annotator 0 consistently.
        edits = [
            edit
            for edit in edits
            if edit["annotator"] == "0"
        ]

        # Remove "no error" annotations.
        edits = [
            edit
            for edit in edits
            if not (
                edit["start"] == -1
                and edit["end"] == -1
            )
        ]

        if not edits:
            continue

        corrected = apply_edits(
            source,
            edits,
        )

        yield {
            "source": clean_tokenization(source),
            "corrected": clean_tokenization(corrected),
            "edits": edits,
            "source_file": str(path),
        }


def normalize_for_trivial_comparison(text):
    """
    Ignore punctuation and capitalisation when checking
    whether a correction is trivial.
    """

    text = text.lower()

    text = re.sub(
        r"[^\w\s]",
        "",
        text,
    )

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    return text.strip()


def is_trivial_only(item):
    source = normalize_for_trivial_comparison(
        item["source"]
    )

    corrected = normalize_for_trivial_comparison(
        item["corrected"]
    )

    return source == corrected


def is_good_candidate(item):
    source = item["source"]
    corrected = item["corrected"]
    edits = item["edits"]

    # Must be a question.
    if not source.endswith("?"):
        return False

    # Only one question per test item.
    if source.count("?") != 1:
        return False

    word_count = len(
        source.split()
    )

    if not (
        MIN_WORDS
        <= word_count
        <= MAX_WORDS
    ):
        return False

    # Avoid highly complex multi-error examples.
    if len(edits) > MAX_EDITS:
        return False

    if source == corrected:
        return False

    # Exclude punctuation/capitalisation-only changes.
    if is_trivial_only(item):
        return False

    return True


def main():
    m2_files = sorted(
        DATA_DIR.rglob("*.m2")
    )

    print(
        f"Found {len(m2_files)} M2 files."
    )

    candidates = []

    for path in m2_files:
        print(
            f"Reading {path}"
        )

        for item in parse_m2_file(path):
            if is_good_candidate(item):
                candidates.append(item)

    print()
    print(
        f"Found {len(candidates)} "
        "suitable learner questions."
    )

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "learner_question",
                "gold_correction",
                "error_types",
                "source_file",
            ],
        )

        writer.writeheader()

        for i, item in enumerate(
            candidates,
            start=1,
        ):
            writer.writerow({
                "id": i,
                "learner_question":
                    item["source"],
                "gold_correction":
                    item["corrected"],
                "error_types":
                    "; ".join(
                        edit["error_type"]
                        for edit in item["edits"]
                    ),
                "source_file":
                    item["source_file"],
            })

    print()
    print(
        f"Wrote {len(candidates)} "
        f"questions to {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()