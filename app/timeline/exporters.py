import csv
import io


COLUMNS = ("Sequence", "Timestamp", "Timestamp Status", "Event Number", "Event Label",
           "Category", "Severity", "Source System", "Username", "IP Address", "Device ID",
           "Evidence Number", "Importance", "Bookmarked", "Investigator Note")


def timeline_csv(run):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    for entry in run.entries:
        event = entry.normalized_event
        writer.writerow((entry.sequence_number, entry.displayed_timestamp.isoformat() if entry.displayed_timestamp else "",
                         entry.timestamp_status, event.event_number, entry.event_label, event.event_category,
                         event.severity, event.source_system or "", event.username or "", event.ip_address or "",
                         event.device_id or "", event.evidence.evidence_number, entry.importance,
                         "Yes" if entry.is_bookmarked else "No", entry.investigator_note or ""))
    return "\ufeff" + output.getvalue()
