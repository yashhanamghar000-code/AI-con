# -*- coding: utf-8 -*-
"""
Layered college entity resolution.

Sequence (first confident layer wins, deterministic until the last):
  1 institute-code / record-id   2 exact official name   3 curated alias (data/college_aliases.json)
  4 auto aliases (core name, initialism)   5 typo-tolerant fuzzy   6 semantic (optional embedder)
Ambiguity is never guessed: several candidates -> ``needs_clarification`` with a short question.
The institute code is the stable identity; every result carries a confidence and the layer used.
Never resolves on city alone or on loose similarity: fuzzy/semantic need a high score AND a clear margin.
"""
import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

ALIAS_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "college_aliases.json"

_SYNONYMS = {"engg": "engineering", "coll": "college", "tech": "technology", "inst": "institute",
             "univ": "university", "comp": "computer", "sci": "science", "mgmt": "management"}
_NOISE = {"of", "and", "the", "for", "in", "at", "a", "an", "to", "is", "it", "me", "my", "about", "tell",
          "what", "how", "good", "compare", "vs", "versus", "with", "college", "colleges", "institute",
          "engineering", "technology", "trust", "society", "education", "shikshan", "prasarak", "mandal",
          "sanstha", "pratishthan", "dr", "shri", "smt", "placement", "placements", "cutoff", "fees", "fee",
          "hostel", "branches", "branch", "available", "are", "do", "does", "can", "get", "i", "on", "pune"}
_ACRONYM_SKIP = {"of", "and", "the", "for", "in", "at", "dr", "shri", "smt", "s", "college", "trust", "society"}
MIN_FUZZY = 0.86
MARGIN = 0.06


def norm(text: str) -> str:
    t = (text or "").lower().replace("&", " and ")
    t = re.sub(r"\b([a-z])\.\s*(?=[a-z]\b)", r"\1", t)          # d. y. -> dy
    t = re.sub(r"\.", "", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return " ".join(_SYNONYMS.get(w, w) for w in t.split())


def core_name(official: str) -> str:
    """Drop the trust prefix ("Bansilal ... Trust's Vishwakarma Institute ...") and the address tail."""
    s = re.split(r"\b[\w.\s&-]*?['’`]s\s+", official)[-1] if re.search(r"['’`]s\s", official) else official
    return s.split(",")[0].strip()


def _one_edit(a: str, b: str) -> bool:
    """Damerau distance <= 1."""
    if a == b:
        return True
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if abs(len(a) - len(b)) == 1:
        s, l = (a, b) if len(a) < len(b) else (b, a)
        return any(l[:i] + l[i + 1:] == s for i in range(len(l)))
    return False


@dataclass
class EntityResolution:
    status: str                       # resolved | needs_clarification | not_found
    institute_code: Optional[str] = None
    institute_name: Optional[str] = None
    confidence: float = 0.0
    layer: str = ""
    candidates: List[Dict[str, str]] = field(default_factory=list)
    question: Optional[str] = None
    mention: Optional[str] = None

    @property
    def matched(self) -> bool:
        return self.status == "resolved"


_NATIONAL_ACRONYMS = {"iit", "nit", "iiit", "iisc", "iim", "iiser", "aiims", "bits", "ism"}


class EntityResolver:
    def __init__(self, registry: Dict[str, Dict], alias_file: Path = ALIAS_FILE,
                 embedder: Optional[Callable[[str], List[Dict]]] = None,
                 code_to_name: Optional[Dict[str, str]] = None):
        """registry: official_name -> {"institute_code": str|None}. Only colleges with a code are resolvable.
        code_to_name: every known code spelling (cutoff-index codes differ from registry codes for some
        institutes, e.g. COEP 06006 vs 16006) -> official name, so curated aliases resolve to one identity."""
        self.code_variants: Dict[str, str] = {}
        self.by_code: Dict[str, str] = {}
        for name, e in registry.items():
            code = (e or {}).get("institute_code")
            if code:
                self.by_code[str(code).zfill(5)] = name
        self.embedder = embedder
        name_to_code = {n: c for c, n in self.by_code.items()}
        for variant, name in (code_to_name or {}).items():
            if name in name_to_code:
                self.code_variants[str(variant).zfill(5)] = name_to_code[name]
        self.alias: Dict[str, List[str]] = {}
        self.layer_of: Dict[str, str] = {}
        self._norm_name = {c: norm(n) for c, n in self.by_code.items()}
        self._build_auto()
        self._load_curated(alias_file)

    # ---- index building -------------------------------------------------
    def _add(self, key: str, code: str, layer: str) -> None:
        if not key or len(key) < 2:
            return
        codes = self.alias.setdefault(key, [])
        if code not in codes:
            codes.append(code)
        self.layer_of.setdefault(key, layer)

    def _build_auto(self) -> None:
        for code, official in self.by_code.items():
            core = norm(core_name(official))
            self._add(core, code, "auto_core")
            words = [w for w in core.split() if w not in _ACRONYM_SKIP]
            acronym = "".join(w[0] for w in words)
            # "Ideal Institute of Technology" must not answer to "IIT": national institutes (IIT, NIT, IIIT...)
            # are not in Maharashtra CAP, and students who type these mean them.
            if len(words) >= 3 and acronym not in _NATIONAL_ACRONYMS:
                self._add(acronym, code, "auto_acronym")

    def _load_curated(self, path: Path) -> None:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))["aliases"]
        except Exception:
            return
        for key, codes in data.items():
            valid = list(dict.fromkeys(self.code_variants.get(c, c) for c in codes if self.code_variants.get(c, c) in self.by_code))
            for c in valid:
                self._add(norm(key), c, "alias")
            if valid:
                self.layer_of[norm(key)] = "alias"

    # ---- resolution -----------------------------------------------------
    def _label(self, code: str) -> str:
        name = self.by_code[code]
        core = core_name(name)
        tail = name.split(",")[1].strip() if "," in name else ""
        return f"{core} ({tail})" if tail and tail.lower() not in core.lower() else core

    def _clarify(self, codes: List[str], mention: str, conf: float) -> EntityResolution:
        codes = codes[:6]
        labels = [self._label(c) for c in codes]
        q = f"Which \"{mention}\" do you mean — " + "; ".join(labels[:-1]) + (f"; or {labels[-1]}?" if len(labels) > 1 else "?")
        return EntityResolution("needs_clarification", confidence=conf, layer="ambiguous", mention=mention,
                                candidates=[{"institute_code": c, "institute_name": self.by_code[c], "label": l}
                                            for c, l in zip(codes, labels)], question=q)

    def _resolved(self, code: str, conf: float, layer: str, mention: str) -> EntityResolution:
        return EntityResolution("resolved", code, self.by_code[code], conf, layer, mention=mention)

    def _narrow(self, codes: List[str], leftover: List[str]) -> List[str]:
        """Use remaining query words (e.g. a locality) to pick among family members. Name text only, never city alone."""
        scored = [(sum(1 for w in leftover if len(w) > 3 and w in self._norm_name[c].split()), c) for c in codes]
        best = max(s for s, _ in scored)
        return [c for s, c in scored if s == best] if best > 0 else codes

    def resolve(self, query: str) -> EntityResolution:
        raw = query or ""
        m = re.search(r"\bMHHEI_\d{5}\b", raw, re.I)
        for cand in re.findall(r"\b\d{4,5}\b", raw):
            code = self.code_variants.get(cand.zfill(5), cand.zfill(5))
            if code in self.by_code:
                return self._resolved(code, 1.0, "code", cand)
        q = norm(raw)
        if not q:
            return EntityResolution("not_found")
        for code, nn in self._norm_name.items():
            if nn and nn in q and len(nn) > 12:
                return self._resolved(code, 1.0, "exact_name", self.by_code[code])
        toks = q.split()

        # alias / acronym: longest n-gram hit
        for n in range(min(6, len(toks)), 0, -1):
            for i in range(len(toks) - n + 1):
                gram = toks[i:i + n]
                key = " ".join(gram)
                if key in self.alias and not (n == 1 and key in _NOISE):
                    codes = self.alias[key]
                    leftover = toks[:i] + toks[i + n:]
                    layer = self.layer_of.get(key, "alias")
                    if len(codes) > 1:
                        codes = self._narrow(codes, leftover)
                    if len(codes) == 1:
                        return self._resolved(codes[0], 0.97 if layer == "alias" else 0.93, layer, key)
                    return self._clarify(codes, key, 0.5)

        # typo-tolerant fuzzy over alias keys
        keys = list(self.alias)
        best: Dict[str, float] = {}
        for n in range(min(4, len(toks)), 0, -1):
            for i in range(len(toks) - n + 1):
                gram = " ".join(toks[i:i + n])
                if len(gram) < 4 or all(w in _NOISE for w in toks[i:i + n]):
                    continue
                for k in difflib.get_close_matches(gram, [k for k in keys if k[0] == gram[0] and abs(len(k) - len(gram)) <= 3],
                                                   n=3, cutoff=MIN_FUZZY):
                    s = difflib.SequenceMatcher(None, gram, k).ratio()
                    best[k] = max(best.get(k, 0), s)
        # short acronyms: accept a single edit (substitution/transposition/insertion) if it is unambiguous
        for n in range(min(2, len(toks)), 0, -1):
            for i in range(len(toks) - n + 1):
                gram = " ".join(toks[i:i + n])
                if 4 <= len(gram) <= 8 and gram not in self.alias and not all(w in _NOISE for w in toks[i:i + n]):
                    near = [k for k in keys if k[0] == gram[0] and (len(k) == len(gram) or (len(gram) >= 6 and abs(len(k) - len(gram)) == 1)) and _one_edit(gram, k)]
                    if len(near) > 1:  # prefer a pure transposition (vjit -> vjti) over a substitution (viit)
                        near = [k for k in near if sorted(k) == sorted(gram)] or near
                    if len(near) == 1:
                        best[near[0]] = max(best.get(near[0], 0), 0.88)
        if best:
            ranked = sorted(best.items(), key=lambda kv: -kv[1])
            top_k, top_s = ranked[0]
            rivals = [k for k, s in ranked[1:] if top_s - s < MARGIN and set(self.alias[k]) != set(self.alias[top_k])]
            codes = self.alias[top_k]
            if rivals:
                codes = list(dict.fromkeys(codes + [c for k in rivals for c in self.alias[k]]))
                return self._clarify(codes, top_k, top_s)
            if len(codes) == 1:
                return self._resolved(codes[0], round(top_s * 0.9, 2), "fuzzy", top_k)
            return self._clarify(codes, top_k, top_s)

        # optional semantic layer (embedding top-k); only trusted with a high score and a clear margin
        if self.embedder:
            hits = self.embedder(raw) or []
            hits = [h for h in hits if str(h.get("institute_code", "")).zfill(5) in self.by_code]
            if hits and hits[0]["score"] >= 0.82 and (len(hits) == 1 or hits[0]["score"] - hits[1]["score"] >= 0.05):
                return self._resolved(str(hits[0]["institute_code"]).zfill(5), round(hits[0]["score"] * 0.9, 2),
                                      "semantic", raw[:40])
            if hits and hits[0]["score"] >= 0.7:
                return self._clarify([str(h["institute_code"]).zfill(5) for h in hits[:4]], raw[:40], hits[0]["score"])
        if m:
            return EntityResolution("not_found", mention=m.group(0))
        return EntityResolution("not_found")

    def resolve_all(self, query: str, limit: int = 4) -> List[EntityResolution]:
        """Every distinct college mentioned (for "compare X and Y"). Ambiguous mentions are returned as such."""
        out, text = [], query or ""
        for _ in range(limit):
            r = self.resolve(text)
            if r.status == "not_found":
                break
            out.append(r)
            if not r.mention:
                break
            pat = re.compile(r"" + r"\W*".join(map(re.escape, r.mention.split())) + r"", re.I)
            nxt = pat.sub(" ", text, count=1) if pat.search(text) else norm(text).replace(r.mention, " ", 1)
            if nxt == text:
                break
            text = nxt
        seen, uniq = set(), []
        for r in out:
            k = r.institute_code or tuple(c["institute_code"] for c in r.candidates)
            if k not in seen:
                seen.add(k)
                uniq.append(r)
        return uniq
