/*
 * MedForensics AI optional ESP32 synthetic IoMT telemetry generator.
 * USB serial only. No Wi-Fi, network scanning, clinical measurements,
 * device control, medication data, malware, or attack code.
 */

const unsigned long HEARTBEAT_INTERVAL_MS = 10000;
const int OPTIONAL_BUTTON_PIN = 0;  // BOOT button on many development boards.
const char* FORENSIC_DEMO_MODE = "NORMAL";
unsigned long lastHeartbeat = 0;
unsigned long sequenceNumber = 0;
bool lastButtonState = HIGH;

void emitEvent(const char* eventType, const char* category, const char* severity, const char* message) {
  sequenceNumber++;
  Serial.print("{\"protocol\":\"MF-EDGE/1.0\",\"sequence\":");
  Serial.print(sequenceNumber);
  Serial.print(",\"device_uptime_ms\":");
  Serial.print(millis());
  Serial.print(",\"event_type\":\"");
  Serial.print(eventType);
  Serial.print("\",\"category\":\"");
  Serial.print(category);
  Serial.print("\",\"severity\":\"");
  Serial.print(severity);
  Serial.print("\",\"message\":\"");
  Serial.print(message);
  Serial.print("\",\"metadata\":{\"demo\":true,\"mode\":\"");
  Serial.print(FORENSIC_DEMO_MODE);
  Serial.println("\"}}");
}

void setup() {
  Serial.begin(115200);
  pinMode(OPTIONAL_BUTTON_PIN, INPUT_PULLUP);
  delay(300);
  emitEvent("device_started", "System", "Informational", "Synthetic ESP32 edge telemetry started");
  emitEvent("authentication_success", "Authentication", "Low", "Synthetic local demonstration authentication succeeded");
  emitEvent("configuration_access", "Configuration Change", "Low", "Synthetic read-only configuration access event");
  emitEvent("device_warning", "Medical Device", "Medium", "Synthetic device warning generated for forensic demonstration");
}

void loop() {
  unsigned long now = millis();
  if (now - lastHeartbeat >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeat = now;
    emitEvent("heartbeat", "Availability", "Informational", "Synthetic ESP32 edge heartbeat");
  }
  bool buttonState = digitalRead(OPTIONAL_BUTTON_PIN);
  if (lastButtonState == HIGH && buttonState == LOW) {
    emitEvent("demo_marker", "Security", "Low", "Synthetic optional button demonstration marker");
  }
  lastButtonState = buttonState;
  delay(25);
}
