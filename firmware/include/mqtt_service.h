#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <MQTT.h>
#include "app_config.h"
#include "app_types.h"

class MqttService {
public:
    void begin(const char* deviceId);
    void loop();
    bool isConnected();
    bool ensureConnected(const String& brokerIp);
    // True only after the broker acknowledged (PUBACK) every message of the packet.
    bool publishTelemetry(const TelemetryPacket& pkt);

private:
    bool publishJson(const char* topic, const JsonDocument& doc);

    WiFiClient wifiClient_;
    MQTTClient mqttClient_{MQTT_BUFFER_SIZE};
    String currentBrokerIp_;
    String clientId_;

    char topicTelemetry_[64] = {};
    char topicSync_[64]      = {};
    char topicAlert_[64]     = {};
    char topicStatus_[64]    = {};
};
