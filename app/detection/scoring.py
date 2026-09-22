def confidence_for(events, threshold_exceeded=False, consistent_identity=False):
    score = .60
    basis = ["base rule threshold met"]
    if threshold_exceeded: score += .10; basis.append("threshold exceeded")
    if consistent_identity: score += .10; basis.append("consistent identifier")
    if len({e.evidence_id for e in events}) > 1: score += .10; basis.append("multiple evidence sources")
    if all(e.event_timestamp for e in events): score += .10; basis.append("all supporting events timestamped")
    elif any(e.event_timestamp is None for e in events): score -= .10; basis.append("missing timestamp reduced confidence")
    if sum(e.confidence for e in events) / len(events) < .6: score -= .10; basis.append("low parser extraction confidence")
    return max(.4, min(1.0, round(score, 2))), "; ".join(basis)
