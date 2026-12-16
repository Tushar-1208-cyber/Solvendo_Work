#!/usr/bin/env python3
"""
Problem A: Company Record Reconciler
Matches company records between register_a.csv and register_b.csv using
multi-stage normalization, multi-key blocking, and multi-field scoring.

Pure Python 3 standard library implementation for clean, offline Linux execution.
"""

import collections
import csv
import difflib
import re
import sys
import time
import unicodedata

NULL_TOKENS = {"", "-", "--", "n/a", "na", "none", "null", "unknown", "."}

# Multi-word legal suffixes (up to 4 tokens) -> canonical group
MULTI_SUFFIXES = {
    ("s", "a", "r", "l"): "SARL",
    ("p", "l", "c"): "PLC",
    ("p", "t", "e", "ltd"): "PTE_LTD",
    ("p", "v", "t", "ltd"): "PVT_LTD",
    ("private", "limited"): "PVT_LTD",
    ("pvt", "limited"): "PVT_LTD",
    ("pvt", "ltd"): "PVT_LTD",
    ("pte", "ltd"): "PTE_LTD",
    ("pte", "limited"): "PTE_LTD",
    ("co", "ltd"): "LTD",
    ("co", "limited"): "LTD",
    ("kabushiki", "kaisha"): "KK",
    ("a", "g"): "AG",
    ("b", "v"): "BV",
    ("n", "v"): "NV",
    ("k", "k"): "KK",
    ("s", "a"): "SA",
    ("l", "l", "c"): "LLC",
}

SINGLE_SUFFIXES = {
    "ltd": "LTD",
    "lltd": "LTD",
    "td": "LTD",
    "limited": "LTD",
    "limted": "LTD",
    "inc": "INC",
    "incorporated": "INC",
    "incorrporated": "INC",
    "corp": "CORP",
    "corporation": "CORP",
    "llc": "LLC",
    "lc": "LLC",
    "plc": "PLC",
    "gmbh": "GMBH",
    "ag": "AG",
    "aktiengesellschaft": "AG",
    "sarl": "SARL",
    "sa": "SA",
    "bv": "BV",
    "nv": "NV",
    "kk": "KK",
    "kaisha": "KK",
    "ltda": "LTDA",
    "fze": "FZE",
    "ze": "FZE",
}

ABBREV_MAP = {
    "tech": "technologies",
    "elec": "electronics",
    "inds": "industries",
    "ind": "industries",
    "intl": "international",
    "bros": "brothers",
    "infra": "infrastructure",
    "pharma": "pharmaceuticals",
    "mfg": "manufacturing",
    "chem": "chemicals",
    "eng": "engineering",
    "sys": "systems",
    "svc": "services",
    "svcs": "services",
    "natl": "national",
}

# Only pure connector/generic modifiers (NOT sector words!)
CONNECTOR_WORDS = {
    "and", "co", "sons", "son", "brothers", "group", "global",
    "international", "overseas", "allied", "united", "general",
    "national", "worldwide", "associates", "partners",
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

CITY_ALIASES = {
    "munich": "munchen",
    "cologne": "koln",
    "nyc": "new york",
    "new york city": "new york",
    "bengaluru": "bangalore",
    "mumbai": "bombay",
}

PUNCT_RE = re.compile(r"[^a-z0-9\s]")
SPACE_RE = re.compile(r"\s+")
DATE_ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
DATE_SLASH_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
DATE_TEXT_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$")
DATE_YEAR_RE = re.compile(r"^(\d{4})$")


def fold_ascii(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def clean_val(s: str) -> str:
    s = s.strip()
    if s.lower() in NULL_TOKENS:
        return ""
    return s


def consonant_skeleton(word: str) -> str:
    if not word:
        return ""
    res = [word[0]]
    for ch in word[1:]:
        if ch not in "aeiouy" and ch != res[-1]:
            res.append(ch)
    return "".join(res)


def bigrams(s: str):
    if len(s) < 2:
        return frozenset((s,)) if s else frozenset()
    return frozenset(s[i:i + 2] for i in range(len(s) - 1))


def bigram_dice(bg1: frozenset, bg2: frozenset) -> float:
    if not bg1 or not bg2:
        return 0.0
    return 2.0 * len(bg1 & bg2) / (len(bg1) + len(bg2))


def normalize_name(raw_name: str):
    """Return (core_name, core_tokens, distinctive_tokens, suffix_group)."""
    if not raw_name:
        return "", (), (), ""
    s = fold_ascii(raw_name).lower().replace("&", " and ")
    s = PUNCT_RE.sub(" ", s)
    s = SPACE_RE.sub(" ", s).strip()
    if not s:
        return "", (), (), ""

    tokens = s.split()
    suffix_group = ""

    # Strip multi-word suffix (check 4, 3, 2 tokens)
    for n in (4, 3, 2):
        if len(tokens) > n:
            tail = tuple(tokens[-n:])
            if tail in MULTI_SUFFIXES:
                suffix_group = MULTI_SUFFIXES[tail]
                tokens = tokens[:-n]
                break

    # Strip single-word suffix
    if not suffix_group and tokens:
        grp = SINGLE_SUFFIXES.get(tokens[-1])
        if grp:
            suffix_group = grp
            tokens = tokens[:-1]

    # Handle space-split suffix typo like "holdingsi ncorporated"
    if not suffix_group and len(tokens) >= 2:
        last2_joined = tokens[-2] + tokens[-1]
        for suf_word, grp in (("incorporated", "INC"), ("limited", "LTD"), ("corporation", "CORP")):
            if last2_joined.endswith(suf_word) and len(last2_joined) > len(suf_word):
                prefix_rem = last2_joined[:-len(suf_word)]
                suffix_group = grp
                tokens = tokens[:-2] + ([prefix_rem] if prefix_rem else [])
                break

    # Remove trailing 'and' or 'co' left behind after suffix stripping
    while len(tokens) > 1 and tokens[-1] in {"co", "and"}:
        tokens.pop()

    # Expand abbreviations
    tokens = [ABBREV_MAP.get(t, t) for t in tokens]

    core_name = " ".join(tokens)
    core_tokens = tuple(tokens)
    distinctive = tuple(t for t in tokens if t not in CONNECTOR_WORDS and len(t) >= 3)
    if not distinctive and tokens:
        distinctive = tuple(t for t in tokens if len(t) >= 2)
    return core_name, core_tokens, distinctive, suffix_group


def normalize_city(raw_city: str, raw_addr: str) -> str:
    c = clean_val(raw_city)
    if not c and raw_addr and "," in raw_addr:
        c = raw_addr.rsplit(",", 1)[-1].strip()
    if not c:
        return ""
    c = fold_ascii(c).lower()
    c = PUNCT_RE.sub(" ", c)
    c = SPACE_RE.sub(" ", c).strip()
    return CITY_ALIASES.get(c, c)


def cities_compatible(c1: str, c2: str):
    if not c1 or not c2:
        return None
    if c1 == c2:
        return True
    if (len(c1) == 3 and c2.startswith(c1)) or (len(c2) == 3 and c1.startswith(c2)):
        return True
    return False


def normalize_address(raw_addr: str):
    a = clean_val(raw_addr)
    if not a:
        return "", ""
    a = fold_ascii(a).lower()
    a = PUNCT_RE.sub(" ", a)
    a = SPACE_RE.sub(" ", a).strip()
    toks = a.split()
    house_num = toks[0] if toks and toks[0].isdigit() else ""
    return a, house_num


def parse_date(raw_date: str):
    d = clean_val(raw_date)
    if not d:
        return None, frozenset()
    m = DATE_ISO_RE.match(d)
    if m:
        y, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return y, frozenset({(y, mo, da)})
    m = DATE_SLASH_RE.match(d)
    if m:
        p1, p2, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        opts = set()
        if 1 <= p2 <= 12 and 1 <= p1 <= 31:
            opts.add((y, p2, p1))
        if 1 <= p1 <= 12 and 1 <= p2 <= 31:
            opts.add((y, p1, p2))
        return y, frozenset(opts)
    m = DATE_TEXT_RE.match(d)
    if m:
        da, mon_s, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo = MONTHS.get(mon_s)
        if mo:
            return y, frozenset({(y, mo, da)})
    m = DATE_YEAR_RE.match(d)
    if m:
        return int(m.group(1)), frozenset()
    return None, frozenset()


def date_compatibility(y1, d1, y2, d2):
    if y1 is None or y2 is None:
        return "missing"
    if y1 != y2:
        return "conflict"
    if d1 and d2:
        if d1 & d2:
            return "exact"
        return "conflict"
    return "year"


def load_records(path: str):
    records = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rid = row["record_id"].strip()
            raw_name = clean_val(row["name"])
            core_name, core_tokens, dist_tokens, suffix_grp = normalize_name(raw_name)
            jur = clean_val(row["jurisdiction"]).upper()
            addr_norm, house_num = normalize_address(row["address_line"])
            city = normalize_city(row["city"], row["address_line"])
            inc_year, inc_dates = parse_date(row["incorporated"])
            ref_raw = clean_val(row["registry_ref"])
            ref_num = ref_raw[1:] if len(ref_raw) > 1 and ref_raw[1:].isdigit() else ref_raw

            records.append({
                "id": rid,
                "core": core_name,
                "compact": core_name.replace(" ", ""),
                "bg": bigrams(core_name),
                "tokens": core_tokens,
                "token_set": frozenset(core_tokens),
                "dist": dist_tokens,
                "dist_set": frozenset(dist_tokens),
                "suffix": suffix_grp,
                "jur": jur,
                "city": city,
                "addr": addr_norm,
                "house": house_num,
                "year": inc_year,
                "dates": inc_dates,
                "ref": ref_num,
            })
    return records


def build_indexes(b_recs):
    idx_compact = collections.defaultdict(list)
    idx_sorted = collections.defaultdict(list)
    idx_token = collections.defaultdict(list)
    idx_skel = collections.defaultdict(list)
    idx_ref = collections.defaultdict(list)
    idx_addr = collections.defaultdict(list)
    idx_date_city = collections.defaultdict(list)

    for i, r in enumerate(b_recs):
        if r["compact"]:
            idx_compact[r["compact"]].append(i)
        if r["tokens"]:
            idx_sorted[" ".join(sorted(r["tokens"]))].append(i)
        for t in r["dist_set"]:
            idx_token[t].append(i)
            sk = consonant_skeleton(t)
            if len(sk) >= 3:
                idx_skel[sk].append(i)
        if r["ref"]:
            idx_ref[r["ref"]].append(i)
        if r["addr"]:
            idx_addr[r["addr"]].append(i)
        if r["dates"] and r["jur"] and r["city"]:
            c_key = r["city"][:3]
            for d in r["dates"]:
                idx_date_city[(r["jur"], c_key, d)].append(i)

    return {
        "compact": idx_compact,
        "sorted": idx_sorted,
        "token": idx_token,
        "skel": idx_skel,
        "ref": idx_ref,
        "addr": idx_addr,
        "date_city": idx_date_city,
    }


def score_pair(a, b, unique_date_city: bool):
    """Score candidate pair (a, b). Returns (score, name_sim) or (-999.0, 0.0)."""
    jur_a, jur_b = a["jur"], b["jur"]
    if jur_a and jur_b and jur_a != jur_b:
        return -999.0, 0.0
    jur_match = bool(jur_a and jur_b and jur_a == jur_b)

    d_compat = date_compatibility(a["year"], a["dates"], b["year"], b["dates"])
    c_compat = cities_compatible(a["city"], b["city"])
    ref_match = bool(a["ref"] and b["ref"] and a["ref"] == b["ref"])
    addr_exact = bool(a["addr"] and b["addr"] and a["addr"] == b["addr"])
    house_conflict = bool(a["house"] and b["house"] and a["house"] != b["house"] and c_compat is True)

    if not ref_match:
        if d_compat == "conflict" and not addr_exact:
            return -999.0, 0.0
        if c_compat is False and not addr_exact:
            return -999.0, 0.0

    # Name similarity
    name_sim = 0.0
    dist_overlap = 0.0
    if a["core"] and b["core"]:
        if a["compact"] == b["compact"]:
            name_sim = 1.0
            dist_overlap = 1.0
        else:
            ts_a, ts_b = a["token_set"], b["token_set"]
            inter = len(ts_a & ts_b)
            union = len(ts_a | ts_b)
            tok_jac = inter / union if union else 0.0

            da, db = a["dist_set"], b["dist_set"]
            if da and db:
                dist_overlap = len(da & db) / max(len(da), len(db))

            dice = bigram_dice(a["bg"], b["bg"])
            if dice >= 0.45 or tok_jac >= 0.40:
                seq = difflib.SequenceMatcher(None, a["core"], b["core"]).ratio()
            else:
                seq = dice * 0.90
            name_sim = max(seq, tok_jac * 0.95)
        name_missing = False
    else:
        name_missing = True

    # Suffix compatibility
    suf_bonus = 0.0
    suf_match = False
    if a["suffix"] and b["suffix"]:
        if a["suffix"] == b["suffix"]:
            suf_bonus = 0.06
            suf_match = True
        else:
            suf_bonus = -0.14

    score = 0.0
    if not name_missing:
        # Require strong name similarity OR strong non-name corroboration
        score += 0.62 * name_sim + 0.18 * dist_overlap + suf_bonus
        # If names share brand but differ in sector (e.g. "Ravika Minerals" vs "Ravika Glass")
        if dist_overlap < 0.60 and name_sim < 0.88 and not (ref_match or addr_exact or (unique_date_city and d_compat == "exact")):
            score -= 0.12
    else:
        if ref_match:
            score += 0.72
        elif addr_exact and d_compat in ("exact", "year"):
            score += 0.75
        elif unique_date_city and d_compat == "exact" and (suf_match or not a["suffix"] or not b["suffix"]):
            score += 0.68
        elif addr_exact and jur_match and c_compat is True:
            score += 0.58
        else:
            return -999.0, 0.0

    # Unique (jurisdiction, city, exact_date) corroboration for renamed companies
    if unique_date_city and d_compat == "exact" and jur_match and c_compat is True:
        if suf_match:
            score += 0.42
        else:
            score += 0.25

    if ref_match:
        score += 0.50
    if jur_match:
        score += 0.08
    if c_compat is True:
        score += 0.10
    elif c_compat is False:
        score -= 0.25

    if addr_exact:
        score += 0.30
    elif house_conflict:
        score -= 0.18

    if d_compat == "exact":
        score += 0.24
    elif d_compat == "year":
        score += 0.12
    elif d_compat == "conflict":
        score -= 0.40

    # Guard against matching a completely empty-metadata B record on weak name match
    if name_sim < 0.94 and not jur_match and c_compat is None and d_compat == "missing" and not ref_match and not addr_exact:
        score -= 0.15

    return score, name_sim


def reconcile(a_path: str, b_path: str, out_path: str, threshold: float = 0.76):
    t0 = time.perf_counter()
    a_recs = load_records(a_path)
    b_recs = load_records(b_path)
    idx = build_indexes(b_recs)

    idx_compact = idx["compact"]
    idx_sorted = idx["sorted"]
    idx_token = idx["token"]
    idx_skel = idx["skel"]
    idx_ref = idx["ref"]
    idx_addr = idx["addr"]
    idx_date_city = idx["date_city"]

    matches = []
    for a in a_recs:
        cands = set()
        if a["compact"]:
            cands.update(idx_compact.get(a["compact"], ()))
        if a["tokens"]:
            cands.update(idx_sorted.get(" ".join(sorted(a["tokens"])), ()))
        for t in a["dist_set"]:
            lst = idx_token.get(t)
            if lst and len(lst) <= 150:
                cands.update(lst)
            sk = consonant_skeleton(t)
            if len(sk) >= 3:
                slst = idx_skel.get(sk)
                if slst and len(slst) <= 80:
                    cands.update(slst)
        if a["ref"]:
            cands.update(idx_ref.get(a["ref"], ()))
        if a["addr"]:
            alst = idx_addr.get(a["addr"])
            if alst and len(alst) <= 25:
                cands.update(alst)

        date_city_cands = set()
        if a["dates"] and a["jur"] and a["city"]:
            c_key = a["city"][:3]
            for d in a["dates"]:
                dlst = idx_date_city.get((a["jur"], c_key, d))
                if dlst and len(dlst) <= 3:
                    date_city_cands.update(dlst)
            cands.update(date_city_cands)

        if not cands:
            continue

        unique_dc = len(date_city_cands) == 1
        scored = []
        for bi in cands:
            sc, nsim = score_pair(a, b_recs[bi], bi in date_city_cands and unique_dc)
            if sc >= threshold:
                scored.append((sc, nsim, b_recs[bi]["id"]))

        if scored:
            scored.sort(reverse=True)
            best_sc = scored[0][0]
            for sc, nsim, bid in scored:
                if sc >= best_sc - 0.05 or nsim >= 0.96:
                    matches.append((a["id"], bid))

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for aid, bid in matches:
            w.writerow([aid, bid])

    elapsed = time.perf_counter() - t0
    print(f"Matched {len(matches):,} pairs in {elapsed:.2f}s", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: reconcile.py <register_a.csv> <register_b.csv> <matches.csv>", file=sys.stderr)
        sys.exit(2)
    reconcile(sys.argv[1], sys.argv[2], sys.argv[3])
