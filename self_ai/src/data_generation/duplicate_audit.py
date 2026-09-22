"""Exact and feature-relevant duplicate auditing without learned similarity."""

from collections import Counter

from .hashing import record_hash
from .split_manager import overlap_report


def _duplicates(values): return sum(count-1 for count in Counter(values).values() if count>1)


def audit(records):
    raw_fingerprints=[record_hash({"observable":r["observable"],"target":r["target"]}) for r in records]
    feature_fingerprints=[record_hash(r["features"]) for r in records]
    cross={}
    for a,b in (("train","validation"),("train","test"),("validation","test")):
        left={record_hash(r["features"]) for r in records if r["split"]==a}; right={record_hash(r["features"]) for r in records if r["split"]==b}
        cross[f"{a}_{b}"]=len(left&right)
    return {
        "duplicate_sample_ids": _duplicates(r["sample_id"] for r in records),
        "duplicate_source_event_ids": _duplicates(r["provenance"]["source_event_id"] for r in records),
        "exact_duplicate_raw_records": _duplicates(raw_fingerprints),
        "identical_feature_vectors": _duplicates(feature_fingerprints),
        "cross_split_identical_feature_vectors": cross,
        "group_overlap": overlap_report(records),
        "interpretation": "Identical feature vectors may be legitimate repeated-looking synthetic activity; scenario/source identity and raw-record duplication are blocking checks."
    }
