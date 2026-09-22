def bound(value): return round(max(0.0,min(1.0,value)),2)

def time_score(seconds, approximate=False):
    if seconds is None:return 0.0
    seconds=abs(seconds)
    if seconds<=60:return 1.0
    if seconds<=300:return .8
    if seconds<=900:return .5
    return .25 if approximate else 0.0

def calculate(required, supported, exact_identifier, action, temporal, distinct_sources, integrity, parser_confidence, contradictions=0, central_conflict=False):
    completeness=bound(supported/required) if required else 0.0
    support=bound(.40*completeness + .15*exact_identifier + .15*action + .10*temporal + .10*min(1,distinct_sources/2) + .05*integrity + .05*parser_confidence)
    contradiction=bound((.6 if central_conflict else 0)+min(.4,.2*contradictions))
    diversity=bound(distinct_sources/3)
    confidence=bound(.40*max(support,contradiction)+.25*completeness+.15*diversity+.10*temporal+.10*integrity)
    return {"support":support,"contradiction":contradiction,"completeness":completeness,"temporal":bound(temporal),"identity":bound(exact_identifier),"diversity":diversity,"confidence":confidence}

def classify(scores, unsuitable=False, all_central=False, any_supported=False):
    if unsuitable:return "Unable to Determine"
    if scores["contradiction"]>=.60:return "Contradicted"
    if scores["support"]>=.80 and scores["contradiction"]<.20 and scores["completeness"]>=.75 and all_central:return "Supported"
    if scores["support"]>=.45 and scores["contradiction"]<.50 and any_supported:return "Partially Supported"
    return "Insufficient Evidence"
