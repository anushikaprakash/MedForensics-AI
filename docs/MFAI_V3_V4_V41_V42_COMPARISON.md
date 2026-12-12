# MFAI V3 / V4 / V4.1 / V4.2 Comparison

| Milestone | Core contribution | Key evidence | Primary limitation | Status |
|---|---|---|---|---|
| V3 | Frozen deterministic incident classifier baseline | Hash-verified release milestone | No cross-domain sequence generalization claim | Preserved |
| V4 | Sequence intelligence and correlation | Meridian locked normal recall 100% | LANL and Juice normal recall 0% | Research-only, preserved |
| V4.1 | Domain-balanced GRU and external normal recovery | LANL normal 100%, Juice normal 100%, Juice supported attack recall 100% | Meridian locked normal recall 8.57%, FPR 91.43% | Research-only, preserved |
| V4.2 | Hierarchical normal gate, hard normals, feature masking, separate correlation gate | New final normal recall 100% on Meridian, LANL, and Juice; Juice attack recall 100% | Combined final correlation recall 63.96%, false split 36.04%; refit instability | Research-only, preserved |

V4.2 demonstrates that the V4/V4.1 normal-domain trade-off is not inevitable on the newly generated holdouts. It does not establish production readiness: the correlation objective failed and the three final domains are heterogeneous in both class support and realism. Meridian is a feature-level simulation, LANL is normal-only, and Juice Shop is a local security-training application.

The four milestone identities remain immutable. V4.2 did not replace the production runtime and is explicitly marked `PROMOTION_CANDIDATE = FALSE`.
