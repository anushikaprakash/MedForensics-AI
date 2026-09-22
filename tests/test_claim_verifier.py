from medforensics.claim_verifier import verify_claim

RECORDS=[{"id":7,"process_name":"powershell.exe","details":"launched -EncodedCommand test"},{"id":8,"event_type":"ransom_note_creation","action":"created","details":"ransom note created"}]

def test_supported_and_unsupported():
    assert verify_claim("PowerShell was used to execute a suspicious encoded command.",RECORDS)["status"] == "Supported"
    assert verify_claim("Malware used a never-seen custom protocol.",RECORDS)["status"] == "Unsupported"

def test_insufficient_clinical_evidence():
    assert verify_claim("Patient records were exfiltrated.",RECORDS)["status"] == "Insufficient Evidence"
