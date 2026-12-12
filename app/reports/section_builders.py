from .constants import SECTIONS


def _executive_summary(context):
    text = f"Case {context['case']['number']} concerns {context['case']['incident_type']}. Available records include {len(context['evidence'])} evidence items, {len(context['events'])} normalized events, {len(context['findings'])} findings, and {len(context['claims'])} verified claims. Current case status: {context['case']['status']}."
    if context.get("connected_assessment"):
        text = context["connected_assessment"] + " " + text
    if "[MEDFORENSICS_DIGITAL_TWIN]" in (context["case"].get("description") or ""):
        text = "SYNTHETIC DIGITAL TWIN EVIDENCE: This report does not represent a real hospital incident. " + text
    if context.get("edge_sources"):
        physical = any(source["hardware_type"] == "ESP32 Synthetic IoMT Device" for source in context["edge_sources"])
        text = (
            "SYNTHETIC EDGE-LAB EVIDENCE: telemetry is cybersecurity-only; "
            + ("Physical Hardware Validation: PENDING; Not Physically Tested. " if physical else "Virtual Edge Validation only. ")
            + text
        )
    return {"text": text}


def build_sections(context,configuration):
    result=[]
    for key,title in SECTIONS:
        if not getattr(configuration,f"include_{key}"):continue
        data={"executive_summary":_executive_summary(context),"case_information":context["case"],"evidence_inventory":context["evidence"],"chain_of_custody":{"evidence_events":context["audit"],"forensic_acquisitions":context.get("acquisitions",[]),"external_tool_runs":context.get("tool_runs",[])},"event_summary":{"total":len(context["events"]),"selected":context["events"][:40]},"timeline":context["timeline"],"findings":context["findings"],"claim_verification":context["claims"],"investigator_notes":context["notes"],"ai_assistance":context["ai"],"mfai_assistance":context.get("mfai",[]),"evidence_gaps":context["gaps"],"recommendations":context["recommendations"],"appendices":{"timeline_run":context["timeline_run"],"combined_investigation_summary":context.get("connected_investigation",{}),"forensic_acquisition":context.get("acquisitions",[]),"metadata_evidence":context.get("metadata_evidence",[]),"mfai_sequence_analysis":context.get("mfai_sequences",[]),"external_forensic_tool_results":context.get("tool_runs",[]),"forensic_correlation_summary":context.get("forensic_correlation",{}),"synthetic_edge_sources":context.get("edge_sources",[])}}[key]
        if key == "ai_assistance":
            data = [{**item, "provenance": "Synthetic/test output — not a live provider result"
                     if "fake" in item.get("provider", "").lower() or "test" in item.get("model", "").lower()
                     else "Stored provider output — not live monitoring"} for item in data]
        result.append({"key":key,"title":title,"data":data})
    return result
