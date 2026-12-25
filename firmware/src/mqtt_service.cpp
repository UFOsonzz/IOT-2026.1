#include "mqtt_service.h"

void MqttService::begin(const char* deviceId) {
    clientId_ = String("esp32-") + deviceId;
    snprintf(topicTelemetry_, sizeof(topicTelemetry_), "gsp/v1/%s/telemetry", deviceId);
    snprintf(topicSync_, sizeof(topicSync_), "gsp/v1/%s/sync", deviceId);
    snprintf(topicAlert_, sizeof(topicAlert_), "gsp/v1/%s/alert", deviceId);
    snprintf(topicStatus_, sizeof(topicStatus_), "gsp/v1/%s/status", deviceId);

    mqttClient_.begin(wifiClient_);
    mqttClient_.setKeepAlive(MQTT_KEEPALIVE_SEC);
    mqttClient_.setTimeout(MQTT_ACK_TIMEOUT_MS);
    mqttClient_.setWill(topicStatus_, "{\"state\":\"OFFLINE\"}", true, MQTT_QOS_AT_LEAST_ONCE);
}

void MqttService::loop() {
    if (mqttClient_.connected()) {
        mqttClient_.loop();
    }
}

bool MqttService::isConnected() {
    return mqttClient_.connected();
}

bool MqttService::ensureConnected(const String& brokerIp) {
    if (brokerIp.isEmpty()) return false;
    if (mqttClient_.connected() && currentBrokerIp_ == brokerIp) return true;

    if (mqttClient_.connected()) {
        mqttClient_.disconnect();
    }

    currentBrokerIp_ = brokerIp;
    mqttClient_.setHost(currentBrokerIp_.c_str(), MQTT_PORT);

    if (mqttClient_.connect(clientId_.c_str())) {
        Serial.printf("[MQTT] Connected to %s:%u\n", currentBrokerIp_.c_str(), MQTT_PORT);
        return publishStatus();
    }

    Serial.printf("[MQTT] Connect failed to %s:%u (err=%d rc=%d)\n", currentBrokerIp_.c_str(), MQTT_PORT,
                  mqttClient_.lastError(), mqttClient_.returnCode());
    return false;
}

// The sensor field is left out while unknown, so the server keeps the last state it was told.
bool MqttService::publishStatus() {
    const gsp::SensorState state = sensorState_;
    const char* payload = "{\"state\":\"ONLINE\"}";
    if (state == gsp::SensorState::OK) payload = "{\"state\":\"ONLINE\",\"sensor\":\"OK\"}";
    if (state == gsp::SensorState::FAULT) payload = "{\"state\":\"ONLINE\",\"sensor\":\"ERROR\"}";
    if (!mqttClient_.publish(topicStatus_, payload, true, MQTT_QOS_AT_LEAST_ONCE)) return false;
    publishedSensorState_ = state;
    return true;
}

void MqttService::reportSensor(gsp::SensorState state) {
    sensorState_ = state;
    if (sensorState_ == publishedSensorState_ || !mqttClient_.connected()) return;
    if (publishStatus()) {
        Serial.printf("[MQTT] Sensor state reported: %s\n", state == gsp::SensorState::OK ? "OK" : "ERROR");
    }
}

bool MqttService::publishJson(const char* topic, const JsonDocument& doc) {
    char payload[768];
    const size_t len = measureJson(doc);
    if (len >= sizeof(payload)) {
        Serial.printf("[MQTT ERROR] Payload too large (%u bytes)\n", static_cast<unsigned>(len));
        return false;
    }
    serializeJson(doc, payload, sizeof(payload));
    return mqttClient_.publish(topic, payload, static_cast<int>(len), false, MQTT_QOS_AT_LEAST_ONCE);
}

bool MqttService::publishTelemetry(const TelemetryPacket& pkt) {
    JsonDocument doc;
    doc["device_id"]   = pkt.device_id;
    doc["seq_no"]      = pkt.seq_no;
    doc["ts_rtc"]      = pkt.ts_rtc;
    doc["temp_c"]      = serialized(String(pkt.temp_c, 2));
    doc["hum_pct"]     = serialized(String(pkt.hum_pct, 2));
    doc["bat_v"]       = serialized(String(pkt.bat_v, 2));
    doc["alert_code"]  = pkt.alert_code;
    doc["sha256_hash"] = pkt.sha256_hash;
    doc["ecdsa_sig"]   = pkt.ecdsa_sig;

    if (!publishJson(pkt.is_backfill ? topicSync_ : topicTelemetry_, doc)) return false;
    if (pkt.alert_code == 0) return true;

    JsonDocument alertDoc;
    alertDoc["device_id"]  = pkt.device_id;
    alertDoc["seq_no"]     = pkt.seq_no;
    alertDoc["ts_rtc"]     = pkt.ts_rtc;
    alertDoc["alert_code"] = pkt.alert_code;
    alertDoc["severity"]   = "CRITICAL";
    alertDoc["temp_c"]     = serialized(String(pkt.temp_c, 2));
    alertDoc["hum_pct"]    = serialized(String(pkt.hum_pct, 2));
    alertDoc["message"]    = "Canh bao vuot nguong nhiet do GSP tai thiet bi bien!";
    return publishJson(topicAlert_, alertDoc);
}
