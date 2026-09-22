# Phase 13 Synthetic Inference Fixtures

These seven local JSON fixtures exercise the supported normalized-event and prior-context contract. They are fictional research demonstrations, not evaluation samples, patient records, forensic proof, or an accuracy benchmark. The generic filenames are never model inputs. `demo_theme` is wrapper metadata read by people only; the CLI supplies only `event` and `prior_events` to MFAI-Core.

Run one example from the repository root:

```powershell
.\.venv\Scripts\python.exe -m self_ai.src.inference.engine --bundle self_ai/models/model_v1_explainable_candidate --input self_ai/examples/inference/example_01.json
```
