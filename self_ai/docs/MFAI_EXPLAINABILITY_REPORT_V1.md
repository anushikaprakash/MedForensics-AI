# MFAI-Core Explainability Report v1

## 1. Why explainability matters

MFAI-Core is digital-forensic investigator assistance. A local explanation helps a reviewer inspect what the model responded to before relying on its output.

## 2. What we explain

Phase 12 explains model behavior, not forensic truth or causality. The target is the predicted-class pre-softmax logit.

## 3. Input-gradient attribution

For predicted class `c`, input gradient calculates `∂z_c/∂x_i`. The implementation propagates a one-hot logit derivative backward through the output Dense layer and ReLU masks directly to the input. It never computes an optimizer step.

## 4. Gradient × input

Signed local attribution is `a_i = x_i × ∂z_c/∂x_i`. Positive values locally support the logit; negative values locally reduce it; neither is a causal claim. Display strength is `|a_i| / Σ|a|` and is not a probability.

## 5. Occlusion

Occlusion effect is `z_c(x) - z_c(x with an eligible feature/group replaced by its frozen reference)`. Binary indicators and normalized counts use documented absence `0`. Reference choice affects the result.

## 6. Feature groups

Hour and weekday sine/cosine pairs are changed together to documented valid reference encodings. Severity is changed as one valid one-hot group to `severity_unknown`. The category group has no defensible neutral state, so it is never occluded; gradient methods remain available for those dimensions.

## 7. Example validation explanations

The fixed audit analyzed `6` synthetic validation examples: `6` correct and `0` incorrect.

Example predicted class: `NORMAL`; top softmax score `0.999999999957`. This example is synthetic validation data.

Top positive gradient×input features:

- `scheduled_authorized_context`: raw `7.46335308066` — Scheduled, approved, authorized, or routine context was observed.
- `severity_informational`: raw `4.66809503421` — Event severity was informational.
- `hostname_present`: raw `2.79952085543` — A hostname value was present.
- `ip_is_private`: raw `2.19581946591` — The parsed IP address was in a private address range.
- `ip_address_present`: raw `2.08145345307` — An IP address value was present.

Top negative gradient×input features:

- `username_present`: raw `-0.978061819353` — A username value was present.
- `same_source_system_events_10m`: raw `-0.842663105079` — Normalized recent event count for the same source system.
- `hour_sin`: raw `-0.136554033844` — Sine component of the event hour encoding.

## 8. Method agreement

Mean top-k Jaccard similarity was `0.793650793651`; median was `0.833333333333`. Mean overlap count was `4.33333333333`. Different methods measure different local behavior, so low agreement is not automatically a failure.

## 9. Attribution stability

Only the six continuous normalized-count dimensions received deterministic perturbations of `1e-06`. Mean/median top-k Jaccard stability were `1` / `1`. This is a narrow local diagnostic, not a robustness certificate.

## 10. Limitations

- Explanations are local and method-dependent.
- Attribution is not causal and correlated inputs can share or shift attribution.
- Dataset v1 is synthetic and templated.
- ReLU activation boundaries can change local gradients.
- Softmax scores are not automatically calibrated probabilities.
- Occlusion depends on its reference values and some groups cannot be validly occluded.
- Tiny perturbations can change rankings; the stability diagnostic is limited.

## 11. Investigator-use policy

> Explanations help an investigator understand what the model responded to. They do not establish guilt, malicious intent, medical harm, negligence, or legal liability.

## How I can explain Phase 12 to my professor

> I did not use SHAP or an external explainability system. I implemented local feature-attribution methods myself. First, I calculate how sensitive the predicted class score is to each input feature. I also test what happens to the prediction score when an input feature is removed or replaced with a reference value. This allows me to show which features influenced the model's behavior. I also hash every model artifact, so the system refuses to load a model if its weights, feature schema, label map or preprocessing configuration has been altered.
