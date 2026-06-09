#!/usr/bin/env python3
import json
import re
import subprocess
import sys
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path("/Users/fergal.mcgee/Documents/Projects/QuestionBankTest")
CSAS_JSON = ROOT / "CSAS" / "ASQuestions.json"
SOURCE_DIR = Path("/Users/fergal.mcgee/Downloads/ASwinter24-25")


TOPIC_KEYWORDS = {
    "1. Information and media": [
        "binary", "hexadecimal", "denary", "bcd", "bit", "byte", "overflow",
        "compression", "bitmap", "vector", "sound", "image", "video",
        "metadata", "code point", "unicode", "ascii",
    ],
    "2. Coms": [
        "network", "router", "switch", "protocol", "ip ", "cloud", "lan",
        "wan", "star topology", "bus topology", "wap", "internet", "packet",
        "transmission", "bandwidth", "latency",
    ],
    "3. Hardware": [
        "usb", "dram", "sram", "optical disc", "buffer", "sensor", "embedded",
        "memory drive", "flash memory", "solid state", "port", "laser",
        "actuator", "control system", "feedback", "device",
    ],
    "4. Processor": [
        "processor", "cpu", "control unit", "system clock", "alu", "fetch",
        "decode", "execute", "register", "core", "cache", "bus width",
    ],
    "5. System SW": [
        "operating system", "utility software", "back-up", "backup",
        "file management", "compressed file", "lossless", "device driver",
        "interrupt", "spooling", "memory management",
    ],
    "6. Security": [
        "security", "tls", "ssl", "encryption", "certificate", "key", "virus",
        "malware", "phishing", "firewall", "authentication", "session key",
    ],
    "7. Ethics": [
        "ethical", "moral", "privacy", "copyright", "licence", "bias",
        "surveillance", "monitoring", "employment", "legal issue",
    ],
    "8. Databases": [
        "database", "sql", "table", "entity", "attribute", "tuple",
        "candidate key", "referential integrity", "primary key", "foreign key",
        "query", "relational", "normalisation",
    ],
    "9.1 Computational Thinking": [
        "logic error", "trace table", "abstraction", "decomposition",
        "computational thinking",
    ],
    "9.2 Algorthims": [
        "algorithm", "sort", "search", "flowchart", "pseudocode",
        "sequence", "selection", "iteration", "validation", "verification",
    ],
    "10.1 Data Types & Records": [
        "data type", "constant", "record", "class ", "constructor",
        "boolean", "real", "integer", "string", "field",
    ],
    "10.2 Arrays": [
        "array", "1d", "2d", "list", "matrix",
    ],
    "10.3 Files": [
        ".txt", "file", "read mode", "write mode", "eof", "openfile",
        "closefile", "text file",
    ],
    "10.4 Abstract Types": [
        "queue", "stack", "linked list", "binary tree", "tree", "node",
        "abstract data type", "adt",
    ],
    "11.1 Program Basics": [
        "module", "function", "procedure", "parameter", "return", "run-time error",
        "divide by zero", "str_to_num", "is_num",
    ],
    "11.2 Constructs": [
        "case", "if ", "otherwise", "while", "repeat", "for loop", "condition",
    ],
    "11.3 Structured Program": [
        "structured program", "subroutine", "maintain", "reusable",
        "code duplication", "library routine",
    ],
    "12.1 Life cycle": [
        "life cycle", "implementation", "maintenance", "analysis", "design",
    ],
    "12.2 Program Design": [
        "design", "interface", "top-down", "stepwise refinement",
    ],
    "12.3 Testing": [
        "test data", "normal data", "boundary data", "abnormal data", "debug",
        "syntax error", "logical error",
    ],
}


ROMAN_MAP = {"i": "", "ii": "_ii", "iii": "_iii", "iv": "_iv", "v": "_v"}


@dataclass
class Part:
    main_question: int
    label: str
    marks: int
    summary: str


def extract_pdf_text(pdf_path: Path) -> str:
    swift_script = f"""
import Foundation
import PDFKit
let url = URL(fileURLWithPath: {json.dumps(str(pdf_path))})
guard let doc = PDFDocument(url: url) else {{
  fputs("failed\\n", stderr)
  exit(1)
}}
for i in 0..<doc.pageCount {{
  if let text = doc.page(at: i)?.string {{
    print("\\n=== PAGE \\(i + 1) ===")
    print(text)
  }}
}}
"""
    result = subprocess.run(
        ["swift", "-"],
        input=swift_script,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout


def normalise_whitespace(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_pdf_lines(text: str):
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("=== PAGE"):
            continue
        if line.startswith("* ") and line.endswith(" *"):
            continue
        if line.startswith("© "):
            continue
        if line.startswith("9618/"):
            continue
        if line.startswith("Page ") and " of " in line:
            continue
        if "DO NOT WRITE IN THIS MARGIN" in line:
            continue
        if line in {"PUBLISHED", "[Turn over", "BLANK PAGE"}:
            continue
        if re.fullmatch(r"\d+", line):
            continue
        lines.append(line)
    return lines


def parse_component(question_pdf: Path, mark_pdf: Path):
    qtext = extract_pdf_text(question_pdf)
    qlines = clean_pdf_lines(qtext)

    blocks = extract_question_blocks(qlines)

    parts = []
    for qnum, block_lines in blocks.items():
        block_text = " ".join(block_lines)
        segments = extract_marked_segments(block_text)
        q_labels = derive_labels_from_segments(qnum, segments)
        for idx, ((summary, marks), label) in enumerate(zip(segments, q_labels), start=1):
            parts.append(Part(qnum, label, marks, cleanup_summary(summary, qnum, idx)))
    return parts


def extract_question_blocks(lines):
    blocks = OrderedDict()
    current = None
    for line in lines:
        match = re.match(r"^(?P<num>[1-9]) (?=[A-Z(])", line)
        if match:
            num = int(match.group("num"))
            if num not in blocks:
                blocks[num] = []
            current = num
            blocks[num].append(line)
        elif current is not None:
            blocks[current].append(line)
    return blocks


def extract_marked_segments(block_text: str):
    text = re.sub(r"\.{3,}", " ", block_text)
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(\[\d+\])", text)
    segments = []
    pending = ""
    for idx in range(0, len(parts) - 1, 2):
        pending += " " + parts[idx]
        mark_token = parts[idx + 1]
        marks = int(mark_token.strip("[]"))
        segments.append((pending.strip(), marks))
        pending = ""
    return segments


def derive_labels_from_segments(qnum: int, segments):
    if len(segments) == 1:
        return [f"{qnum}"]
    labels = []
    current_alpha = ""
    current_roman = 0
    for summary, _marks in segments:
        alpha_match = re.search(r"\(([a-z])\)", summary)
        roman_match = re.search(r"\((i{1,3}|iv|v)\)", summary)
        if alpha_match:
            current_alpha = alpha_match.group(1)
            if roman_match:
                roman = roman_match.group(1).lower()
                current_roman = 1 if roman == "i" else {"ii": 2, "iii": 3, "iv": 4, "v": 5}.get(roman, 1)
            else:
                current_roman = 0
        elif roman_match and current_alpha:
            roman = roman_match.group(1).lower()
            current_roman = 1 if roman == "i" else {"ii": 2, "iii": 3, "iv": 4, "v": 5}.get(roman, current_roman + 1)
        else:
            if not current_alpha:
                current_alpha = "a"
                current_roman = 0
            elif current_roman > 0:
                current_roman += 1
            else:
                current_alpha = chr(ord(current_alpha) + 1)
                current_roman = 0
        if current_roman <= 1:
            labels.append(f"{qnum}{current_alpha}")
        else:
            roman_suffix = {2: "_ii", 3: "_iii", 4: "_iv", 5: "_v"}.get(current_roman, f"_{current_roman}")
            labels.append(f"{qnum}{current_alpha}{roman_suffix}")
    return labels


def build_label(num: int, alpha: str, roman: str) -> str:
    if not alpha:
        return f"{num}"
    if not roman:
        return f"{num}{alpha}"
    suffix = ROMAN_MAP.get(roman.lower(), f"_{roman.lower()}")
    return f"{num}{alpha}{suffix}"


def cleanup_summary(text: str, qnum: int, idx: int) -> str:
    text = re.sub(rf"^{qnum}\s*", "", text).strip()
    text = re.sub(r"^\([a-z]\)\s*", "", text)
    text = re.sub(r"^\((?:i{1,3}|iv|v)\)\s*", "", text)
    text = re.sub(r"^(?:\(?[ivx]+\)?\s*)?(?:[01]{4,}\s*)+", "", text, flags=re.I)
    text = re.sub(r"^\*?\s*\d{6,}\s*\*?\s*", "", text)
    text = re.sub(r"Answer\s*$", "", text, flags=re.I)
    text = re.sub(r"Working\s*$", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" .")
    if not text:
        return f"Question {qnum} part {idx}"
    sentence = text.split(".")[0].strip()
    if len(sentence) >= 20:
        return sentence[:220].rstrip(" ,;:")
    return text[:220].rstrip(" ,;:")


def infer_topic(component: str, group_text: str) -> str:
    text = group_text.lower()
    best_topic = None
    best_score = -1
    for topic, keywords in TOPIC_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > best_score:
            best_score = score
            best_topic = topic
    if best_score <= 0:
        if component in {"11", "12", "13"}:
            return "1. Information and media"
        return "9.2 Algorthims"
    return best_topic


def guess_group_prefix(group_text: str, component: str) -> str:
    text = group_text.lower()
    mapping = [
        ("database", "DB"),
        ("sql", "DB"),
        ("queue", "QUEUE"),
        ("stack", "STACK"),
        ("linked list", "LL"),
        ("binary tree", "BT"),
        ("tree", "TREE"),
        ("file", "FH"),
        ("hash", "HASH"),
        ("array", "ARRAY"),
        ("class ", "CLASS"),
        ("record", "REC"),
        ("constant", "CONST"),
        ("error", "ERR"),
        ("test", "TEST"),
        ("network", "NET"),
        ("router", "NET"),
        ("processor", "CPU"),
        ("cpu", "CPU"),
        ("clock", "CPU"),
        ("security", "SEC"),
        ("tls", "SEC"),
        ("operating system", "OS"),
        ("backup", "SYS"),
        ("compress", "CMP"),
        ("binary", "DR"),
        ("hexadecimal", "DR"),
    ]
    for needle, prefix in mapping:
        if needle in text:
            return prefix
    return "Q"


def paper_label(year: str) -> str:
    return f"October/November 20{year}"


def build_json(year: str, component: str, parts):
    grouped_parts = defaultdict(list)
    grouped_text = {}
    for part in parts:
        grouped_parts[part.main_question].append(part)
    topics = OrderedDict()
    for qnum in sorted(grouped_parts):
        items = grouped_parts[qnum]
        group_text = " ".join(p.summary for p in items)
        topic = infer_topic(component, group_text)
        prefix = guess_group_prefix(group_text, component)
        group_id = f"{prefix}_W{year}_{component}_{qnum}"
        questions = []
        for part in items:
            qid = f"{prefix}_W{year}_{component}_{part.label}"
            tag_label = make_part_tag(part.label)
            questions.append(
                {
                    "question_id": qid,
                    "question_text": part.summary,
                    "images": [f"images/questions{year}/{qid}.png"],
                    "answer_images": [f"images/answers{year}/{qid}A.png"],
                    "points": part.marks,
                    "paper": paper_label(year),
                    "component": int(component),
                    "difficulty": "medium",
                    "tags": [tag_label],
                }
            )
        group_payload = {
            "group_id": group_id,
            "tags": [paper_label(year), f"Paper {component}"],
            "questions": questions,
        }
        topics.setdefault(topic, []).append(group_payload)
    return {"subject": "Computer Science", "topics": topics}


def make_part_tag(label: str) -> str:
    suffix = re.sub(r"^\d+", "", label)
    if not suffix:
        return "Question"
    base = suffix[0].upper()
    extra = suffix[1:].replace("_", "")
    if extra:
        return f"Part {base}({extra.upper()})"
    return f"Part {base}"


def unique_papers():
    papers = {}
    for pdf in SOURCE_DIR.rglob("*.pdf"):
        name = pdf.name
        if "Question Paper" not in name and "Question paper" not in name:
            continue
        m = re.search(r"November 20(\d{2}).*?(\d{2})(?: \(\d+\))?\.pdf$", name, re.I)
        if not m:
            continue
        year, component = m.groups()
        key = ("W" + year, component)
        papers.setdefault(key, pdf)
    return papers


def matching_mark_scheme(year: str, component: str):
    search_year = "20" + year
    for pdf in SOURCE_DIR.rglob("*.pdf"):
        name = pdf.name
        if "Mark Scheme" not in name:
            continue
        if search_year in name and re.search(rf"\b{component}\.pdf$", name):
            return pdf
    return None


def main():
    out_dir = SOURCE_DIR
    papers = unique_papers()
    created = []
    duplicates = []
    for key, kept in papers.items():
        season_year, component = key
        year = season_year[1:]
        all_matches = []
        for pdf in SOURCE_DIR.rglob("*.pdf"):
            if "Question Paper" in pdf.name or "Question paper" in pdf.name:
                m = re.search(r"November 20(\d{2}).*?(\d{2})(?: \(\d+\))?\.pdf$", pdf.name, re.I)
                if m and m.groups() == (year, component):
                    all_matches.append(pdf)
        if len(all_matches) > 1:
            duplicates.extend(sorted(str(p) for p in all_matches if p != kept))
        ms = matching_mark_scheme(year, component)
        if ms is None:
            print(f"Missing mark scheme for W{year} {component}", file=sys.stderr)
            continue
        parts = parse_component(kept, ms)
        payload = build_json(year, component, parts)
        out_path = out_dir / f"AS_W{year}_{component}.json"
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        created.append(out_path)
        print(f"created {out_path}")
    if duplicates:
        print("duplicates ignored:")
        for item in duplicates:
            print(item)


if __name__ == "__main__":
    main()
