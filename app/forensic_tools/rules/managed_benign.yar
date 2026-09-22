/* Safe demonstration rules only. They detect inert synthetic marker text. */
rule MEDFORENSICS_SYNTHETIC_DEMO_MARKER
{
    meta:
        owner = "MedForensics AI"
        purpose = "Benign integration validation"
        version = "1.0"
    strings:
        $marker = "MEDFORENSICS_SAFE_YARA_DEMO_2026" ascii wide
    condition:
        $marker
}
