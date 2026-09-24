"""Optional single-instance embedded monitoring loop for durable-disk hosting."""
import threading


def _loop(app, stop_event):
    from .services import collect_once, process_once
    interval = max(1, int(app.config.get("MONITORING_POLL_INTERVAL_SECONDS", 15)))
    while not stop_event.is_set():
        try:
            with app.app_context():
                collect_once()
                process_once()
        except Exception:
            app.logger.exception("Bounded monitoring cycle failed")
        stop_event.wait(interval)


def start_embedded_worker(app):
    """Start one daemon loop only when explicitly enabled for one web instance."""
    if not app.config.get("MONITORING_EMBEDDED_WORKER"):
        return None
    stop_event = threading.Event()
    thread = threading.Thread(
        target=_loop, args=(app, stop_event),
        name="medforensics-monitoring", daemon=True,
    )
    thread.start()
    thread.stop_event = stop_event
    return thread
