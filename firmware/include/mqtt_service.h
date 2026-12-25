#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <MQTT.h>
#include "app_config.h"
#include "app_types.h"
#include "sensor_health.h"

class MqttService {
public:
    void begin(const char* deviceId);
    void loop();
    bool isConnected();
    bool ensureConnected(const String& brokerIp);
    // Publishes the retained status again whenever the sensor state differs from the last one sent.
    void reportSensor(gsp::SensorState state);
    // True only after the broker acknowledged (PUBACK) every message of the packet.
    bool publishTelemetry(const TelemetryPacket& pkt);

private:
    bool publishStatus();
    bool publishJson(const char* topic, const JsonDocument& doc);

    WiFiClient wifiClient_;
    MQTTClient mqttClient_{MQTT_BUFFER_SIZE};
    String currentBrokerIp_;
    String clientId_;
    gsp::SensorState sensorState_ = gsp::SensorState::UNKNOWN;
    gsp::SensorState publishedSensorState_ = gsp::SensorState::UNKNOWN;

    char topicTelemetry_[64] = {};
    char topicSync_[64]      = {};
    char topicAlert_[64]     = {};
    char topicStatus_[64]    = {};
};
