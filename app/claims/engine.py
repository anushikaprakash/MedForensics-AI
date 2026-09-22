from .extraction import unsuitable_reason
from .matching import find_matches
from .scoring import calculate,classify

def verify(claim):
    reason=unsuitable_reason(claim.claim_text); match=find_matches(claim); required=[e for e in claim.elements if e.is_required]
    supported=set(match["supported"]); contradicted=set(match["contradicted"])
    for element in claim.elements:
        element.element_result="Contradicted" if element.id in contradicted else "Supported" if element.id in supported else "Missing" if element.is_required else "Not Applicable"
    scores=calculate(len(required),len(supported & {e.id for e in required}),1.0 if match["exact"] else 0,1.0 if match["action"] else 0,match["temporal"],len(match["sources"]),match["integrity"],match["parser"],len(contradicted),bool(contradicted))
    result=classify(scores,bool(reason),all(e.element_result=="Supported" for e in required) and bool(required),bool(supported))
    missing=[f"{e.element_type}: {e.element_value}" for e in required if e.element_result=="Missing"]
    if not required:missing.append("No sufficiently specific identifier, action, or time element was extracted.")
    explanation=f"Checked '{claim.claim_text}' against {sum(len(v) for v in match['records'].values())} same-case records. Supported elements: {len(supported)}; contradicted elements: {len(contradicted)}; missing required elements: {len(missing)}. Classification used the published Phase 9 thresholds. Verification confidence combines record strength, completeness, source diversity, time quality, and integrity."
    if reason:explanation=f"Unable to determine: {reason} " + explanation
    return {"result":result,"scores":scores,"links":match["links"],"warnings":match["warnings"],"gaps":missing,"summary":f"System result: {result}. This result evaluates the claim against available case records only.","explanation":explanation,"limitations":"Correlation does not prove causation. Absence is not contradiction. This assessment is not legal proof, medical proof, identity confirmation, guilt, or final attribution.","reviewed":sum(len(v) for v in match["records"].values())}
