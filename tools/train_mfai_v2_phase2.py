"""Command-line entry point for MFAI-Core v2 Phase 2."""
from self_ai.v2.phase2_training import run

if __name__ == "__main__":
    result = run()
    print(f"selected={result['selected_candidate']} reproducible={result['reproducible']} locked_test_access_count={result['locked_test_access_count']}")
