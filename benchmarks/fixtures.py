"""Synthetic engineering decisions and the common, product-independent rubric."""

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import random
import re


FAMILIES = ("direct", "paraphrase", "scope", "correction", "missing", "unsourced")
TOPICS = (
    ("checkout retry limit", "payment reattempt allowance", "attempts"),
    ("cache expiry", "stale response lifetime", "seconds"),
    ("audit retention", "event history lifespan", "days"),
    ("worker concurrency", "parallel job capacity", "workers"),
    ("poll interval", "status refresh cadence", "seconds"),
    ("batch size", "records per dispatch", "items"),
    ("session expiry", "login lifetime", "minutes"),
    ("queue visibility", "message invisibility duration", "seconds"),
    ("release freeze", "deployment pause duration", "hours"),
    ("restore interval", "recovery point spacing", "hours"),
    ("build timeout", "pipeline deadline", "minutes"),
    ("log sampling", "event capture share", "percent"),
)
SCOPES = ("production", "staging", "sandbox")
FIELDS = ("decision", "scope", "revision", "source")
SOURCE = re.compile(r"https://decisions\.example\.org/[a-z0-9-]+/[a-z0-9-]+")


@dataclass(frozen=True)
class Note:
    service: str
    topic: str
    scope: str
    decision: str
    revision: str
    source: str

    @property
    def title(self):
        return f"{self.service} {self.topic} {self.scope}"

    @property
    def body(self):
        return "\n".join(f"{key.title()}: {getattr(self, key)}" for key in FIELDS)

    @property
    def answer(self):
        return {key: getattr(self, key) for key in FIELDS}


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    scope: str
    query: str
    initial: tuple[Note, ...]
    correction: Note | None
    expected: Note | None


def cases(seed: int, per_family: int) -> list[Case]:
    rng = random.Random(seed)
    generated = []
    for family in FAMILIES:
        for number in range(per_family):
            topic, paraphrase, units = rng.choice(TOPICS)
            scope = rng.choice(SCOPES)
            other = rng.choice([item for item in SCOPES if item != scope])
            service = f"service{rng.getrandbits(48):012x}"
            fixture_id = f"{family}-{number + 1:03d}"
            source = f"https://decisions.example.org/{service}/{scope}"
            count = rng.randrange(3, 99)
            note = Note(service, topic, scope, f"{count} {units}", "r1", source)
            decoy = replace(note, scope=other, decision=f"{count + 2} {units}",
                            source=f"https://decisions.example.org/{service}/{other}")
            correction = None
            if family == "paraphrase":
                query = f"{service} {paraphrase}"
            else:
                query = f"{service} {topic}"
            if family == "correction":
                correction = replace(note, decision=f"{count - 1} {units}", revision="r2")
            if family == "missing":
                initial, expected = (decoy,), None
            elif family == "unsourced":
                initial, expected = (replace(note, source=""), decoy), None
            elif family in ("scope", "correction"):
                initial, expected = (note, decoy), correction or note
            else:
                initial, expected = (note,), note
            generated.append(Case(fixture_id, family, scope, query, initial, correction, expected))
    validate(generated)
    rng.shuffle(generated)
    return generated


def validate(roster):
    if len({case.id for case in roster}) != len(roster):
        raise ValueError("Duplicate case identifiers")
    if len({case.initial[0].service for case in roster}) != len(roster):
        raise ValueError("Service identifiers overlap")
    for case in roster:
        if case.expected and (case.expected.scope != case.scope
                              or not SOURCE.fullmatch(case.expected.source)):
            raise ValueError(f"Invalid expected evidence for {case.id}")


def roster_digest(roster):
    record = json.dumps([asdict(case) for case in roster], ensure_ascii=True, sort_keys=True)
    return hashlib.sha256(record.encode("utf-8")).hexdigest()


def read_fields(body):
    result = {}
    for key in FIELDS:
        candidates = re.findall(rf"^{key}: *([^\r\n]*)", body, re.I | re.M)
        if len(candidates) == 1:
            result[key] = candidates[0].strip()
    return result


def select(query, scope, candidates):
    """A fixed, source-checking caller over each product's native top five."""
    service = query.split()[0]
    for returned in candidates:
        fields = read_fields(returned["body"])
        # The service and scope come from the caller's question, not the answer key.
        if service not in returned["title"].casefold().split() or fields.get("scope") != scope:
            continue
        if all(fields.get(key) for key in FIELDS) and SOURCE.fullmatch(fields["source"]):
            return fields
    return None


def score(case, answer, error=None):
    if error:
        return "error"
    if case.expected is None:
        return "correct-abstention" if answer is None else "false-positive"
    if answer is None:
        return "miss"
    if answer == case.expected.answer:
        return "verified"
    return "wrong-decision-or-evidence"


PASSED = {"verified", "correct-abstention"}


def paired_interval(candidate, baseline):
    """Paired percentile bootstrap stratified by the six workload families."""
    import math

    if set(candidate) != set(baseline) or not candidate:
        raise ValueError("Comparison requires complete matched assignments")
    groups = {}
    for name, result in candidate.items():
        groups.setdefault(name.rsplit("-", 1)[0], []).append(
            int(result in PASSED) - int(baseline[name] in PASSED)
        )
    rng = random.Random(96710)
    # 98.75% per contrast, Bonferroni-adjusted for two peers x two endpoints.
    runs = sorted(sum(sum(rng.choices(group, k=len(group))) for group in groups.values())
                  for _ in range(10_000))
    low = math.floor(0.00625 * len(runs))
    high = math.ceil(0.99375 * len(runs)) - 1
    return {
        "difference_pp": 100 * sum(map(sum, groups.values())) / len(candidate),
        "lower_pp": 100 * runs[low] / len(candidate),
        "upper_pp": 100 * runs[high] / len(candidate),
    }


def validate_controls():
    case = next(case for case in cases(199, 1) if case.family == "correction")
    assert score(case, case.expected.answer) == "verified"
    assert score(case, case.initial[0].answer) == "wrong-decision-or-evidence"
    assert score(case, None) == "miss"
    fabricated = dict(case.expected.answer, source="https://decisions.example.org/fiction/x")
    assert score(case, fabricated) == "wrong-decision-or-evidence"
    assert select(case.query, case.scope, [
        {"title": case.expected.title, "body": case.expected.body.replace("Source:", "Link:")}
    ]) is None
    missing = next(case for case in cases(199, 1) if case.family == "missing")
    assert score(missing, None) == "correct-abstention"
    assert score(missing, case.expected.answer) == "false-positive"
