"""Non-fitted Phase 3 feature observables with trailing-only windows."""

from datetime import datetime, timedelta
import ipaddress
import math
import re


CATEGORIES = ["Authentication","Network","File Activity","Medical Device","EHR Access","System","Malware","Configuration Change"]
SEVERITIES = ["Informational","Low","Medium","High","Critical"]


def _dt(value): return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
def _text(event):
    obs=event["observable"]
    return f"{obs.get('event_category','')} {obs.get('event_action','')} {obs.get('description','')}".lower()
def _within(prior, current, minutes):
    now=_dt(current["timestamp"]); then=_dt(prior["timestamp"])
    return bool(now and then and timedelta(0) <= now-then <= timedelta(minutes=minutes))


def extract_features(event, history):
    obs=event["observable"]; stamp=_dt(event["timestamp"]); text=_text(event)
    values={}
    if stamp:
        hour=stamp.hour; weekday=stamp.weekday()
        values.update(hour_sin=math.sin(2*math.pi*hour/24),hour_cos=math.cos(2*math.pi*hour/24),weekday_sin=math.sin(2*math.pi*weekday/7),weekday_cos=math.cos(2*math.pi*weekday/7),after_hours=int(hour>=22 or hour<5),weekend=int(weekday>=5),timestamp_missing=0)
    else: values.update(hour_sin=0.0,hour_cos=0.0,weekday_sin=0.0,weekday_cos=0.0,after_hours=0,weekend=0,timestamp_missing=1)
    slug={"Authentication":"authentication","Network":"network","File Activity":"file_activity","Medical Device":"medical_device","EHR Access":"ehr_access","System":"system","Malware":"malware","Configuration Change":"configuration_change"}
    for category in CATEGORIES: values[f"category_{slug[category]}"]=int(obs.get("event_category")==category)
    values["category_other"]=int(obs.get("event_category") not in CATEGORIES)
    for severity in SEVERITIES: values[f"severity_{severity.lower()}"]=int(obs.get("severity")==severity)
    values["severity_unknown"]=int(obs.get("severity") not in SEVERITIES)
    for key,name in (("username","username_present"),("actor","actor_present"),("ip_address","ip_address_present"),("hostname","hostname_present"),("device_id","device_id_present")): values[name]=int(bool(obs.get(key)))
    try: values["ip_is_private"]=int(ipaddress.ip_address(obs.get("ip_address")).is_private)
    except ValueError: values["ip_is_private"]=0
    values["authentication_failure_indicator"]=int(obs.get("event_category")=="Authentication" and "login" in text and any(x in text for x in ("fail","denied")))
    values["authentication_success_indicator"]=int(obs.get("event_category")=="Authentication" and "login" in text and any(x in text for x in ("success","allowed","authorized")))
    values["connection_blocked_indicator"]=int(obs.get("event_category")=="Network" and any(x in text for x in ("block","denied")))
    values["scheduled_authorized_context"]=int(bool(re.search(r"\b(scheduled|approved|authorized|routine|maintenance)\b",text)))
    values["configuration_change_indicator"]=int(any(x in text for x in ("config_change","configuration change","firmware_change","calibration_change","mode_changed","access_control_change")))
    values["availability_failure_indicator"]=int(any(x in text for x in ("service_stopped","service_unavailable","system_offline","connection_lost","device_disconnected")) and not values["scheduled_authorized_context"])
    upto=history+[event]
    auth=[e for e in upto if _within(e,event,15) and e["observable"].get("event_category")=="Authentication" and e["observable"].get("username")==obs.get("username") and (e["observable"].get("ip_address")==obs.get("ip_address") or e["observable"].get("hostname")==obs.get("hostname")) and "fail" in _text(e)] if obs.get("username") else []
    network=[e for e in upto if _within(e,event,10) and e["observable"].get("event_category")=="Network" and e["observable"].get("ip_address")==obs.get("ip_address")] if obs.get("ip_address") else []
    ehr=[e for e in upto if _within(e,event,10) and e["observable"].get("event_category")=="EHR Access" and e["observable"].get("username")==obs.get("username")] if obs.get("username") else []
    files=[e for e in upto if _within(e,event,5) and e["observable"].get("event_category") in ("File Activity","Malware") and e["observable"].get("hostname")==obs.get("hostname")] if obs.get("hostname") else []
    source=[e for e in upto if _within(e,event,10) and e.get("source_system")==event.get("source_system")] if event.get("source_system") else []
    values.update(same_identity_auth_failures_15m=len(auth),same_ip_network_events_10m=len(network),distinct_hostnames_same_ip_10m=len({e["observable"].get("hostname") for e in network if e["observable"].get("hostname")}),ehr_access_events_same_identity_10m=len(ehr),file_change_events_same_host_5m=len(files),same_source_system_events_10m=len(source))
    return values
