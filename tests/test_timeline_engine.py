from medforensics.timeline_engine import generate_timeline

def test_timeline_sorted():
    records=[{"timestamp":"2026-02-02T00:00:00Z"},{"timestamp":"2026-01-01T00:00:00Z"}]
    assert generate_timeline(records)[0]["timestamp"].startswith("2026-01")
