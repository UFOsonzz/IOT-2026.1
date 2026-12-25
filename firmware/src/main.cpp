#include <Arduino.h>
#include <atomic>
#include "app_config.h"
#include "app_types.h"
#include "crypto_signer.h"
#include "mqtt_service.h"
#include "offline_buffer.h"
#include "peripheral_manager.h"
#include "sensor_health.h"
#include "sequence_store.h"
#include "telemetry_uplink.h"
#include "wifi_manager.h"

namespace {

PeripheralManager g_peripherals;
WifiManager       g_wifi;
MqttService       g_mqtt;
OfflineBuffer     g_offlineBuffer;
TelemetryUplink   g_uplink(g_mqtt, g_offlineBuffer);
QueueHandle_t     g_telemetryQueue = nullptr;
SequenceStore     g_sequence;
// Written by Core 0, reported to the server by Core 1
std::atomic<gsp::SensorState> g_sensorState{gsp::SensorState::UNKNOWN};

// Two decimals, as signed. Adding +0.0f turns -0.0f into 0.0f: SQL has no negative zero, so a
// signature over "-0.00" could not be re-verified from the database.
float roundToCenti(float value) {
    return roundf(value * 100.0f) / 100.0f + 0.0f;
}

// Only the public half can be printed; it is registered in devices.ecdsa_pub_key.
bool handleCryptoCommand(const char* command) {
    if (strcmp(command, "PUBKEY") != 0) return false;
    char pem[crypto::PUBLIC_KEY_PEM_SIZE];
    if (crypto::exportPublicKeyPem(pem, sizeof(pem))) Serial.print(pem);
    else Serial.println(F("[ECDSA ERROR] No device key"));
    return true;
}

// Queued records exist only in RAM: they are lost on power failure.
void printMemoryStatus() {
    Serial.printf("[MEM] queued=%u/%u heap_free=%lu heap_min=%lu largest_block=%lu\n",
                  static_cast<unsigned>(uxQueueMessagesWaiting(g_telemetryQueue)), TELEMETRY_QUEUE_LEN,
                  static_cast<unsigned long>(ESP.getFreeHeap()),
                  static_cast<unsigned long>(ESP.getMinFreeHeap()),
                  static_cast<unsigned long>(ESP.getMaxAllocHeap()));
}

// Core 0: Deterministic sensing, I2C HMI, local alarm relay, and cryptographic signing
void sensingTask(void* pvParameters) {
    uint32_t lastSampleMs = 0;
    uint32_t lastEpoch = 0;
    uint32_t lastStatusMs = 0;
    bool sampleRequested = true;
    gsp::SensorHealth sensorHealth(SENSOR_FAULT_HOLD_MS, SENSOR_RECOVERY_HOLD_MS);

    for (;;) {
        g_peripherals.update();
        const uint32_t now = millis();
        sampleRequested |= g_peripherals.takeSampleRequest();

        const SensorReading r = g_peripherals.reading();
        g_sensorState = sensorHealth.update(r.sensorOk, now);
        g_wifi.setAlertLedOverride(!r.sensorOk || r.alert > 0);

        if ((sampleRequested || now - lastSampleMs >= SAMPLE_INTERVAL_MS)
            && r.sensorOk && r.rtcOk && r.epoch != lastEpoch) {
            lastSampleMs = now;
            lastEpoch = r.epoch;
            sampleRequested = false;

            TelemetryPacket pkt = {};
            strncpy(pkt.device_id, DEVICE_ID, sizeof(pkt.device_id) - 1);
            pkt.seq_no     = g_sequence.next();
            pkt.ts_rtc     = r.epoch;
            pkt.temp_c     = roundToCenti(r.temp);
            pkt.hum_pct    = roundToCenti(r.hum);
            pkt.bat_v      = roundToCenti(r.battery);
            pkt.alert_code = r.alert;

            if (!crypto::signTelemetryPacket(pkt)) {
                Serial.println(F("[Core 0] Signing failed; packet sent as UNSIGNED"));
            }

            if (xQueueSend(g_telemetryQueue, &pkt, 0) != pdPASS) {
                Serial.println(F("[Core 0] Telemetry queue full; packet dropped"));
            }
        }

        if (now - lastStatusMs >= STATUS_LOG_INTERVAL_MS) {
            lastStatusMs = now;
            g_peripherals.printStatus();
            printMemoryStatus();
        }

        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

// Core 1: Non-deterministic I/O: Web Portal, UDP discovery, MQTT publishing, MicroSD buffering
void networkTask(void* pvParameters) {
    Serial.printf("[Core %d] Network task started\n", xPortGetCoreID());
    g_mqtt.begin(DEVICE_ID);
    g_offlineBuffer.begin();

    TelemetryPacket rxPkt;
    uint32_t lastReconnectMs = 0;

    for (;;) {
        g_wifi.run();

        const uint32_t now = millis();
        if (g_wifi.canSendData() && !g_mqtt.isConnected() && (now - lastReconnectMs >= MQTT_RECONNECT_MS)) {
            lastReconnectMs = now;
            const String targetIp = g_wifi.getTargetIP();
            if (!targetIp.isEmpty() && !g_mqtt.ensureConnected(targetIp)) {
                g_wifi.invalidateCache();
            }
        }

        g_mqtt.loop();
        g_mqtt.reportSensor(g_sensorState);

        const bool staConnected = (WiFi.status() == WL_CONNECTED);
        const IPAddress activeIp = staConnected ? WiFi.localIP() : WiFi.softAPIP();
        g_peripherals.setNetwork(staConnected, g_mqtt.isConnected(), activeIp.toString().c_str());

        g_offlineBuffer.maintain();

        // Peek first: a packet leaves the queue only after the broker or the card holds it.
        if (xQueuePeek(g_telemetryQueue, &rxPkt, pdMS_TO_TICKS(50)) == pdPASS && g_uplink.deliver(rxPkt)) {
            xQueueReceive(g_telemetryQueue, &rxPkt, 0);
        }

        // Live packets always go first; the backlog drains in small batches between them.
        if (uxQueueMessagesWaiting(g_telemetryQueue) == 0) {
            g_uplink.syncBacklog(SYNC_BATCH_RECORDS);
        }
        g_peripherals.setStorage(g_offlineBuffer.isReady(), g_offlineBuffer.pendingBytes());

        vTaskDelay(pdMS_TO_TICKS(20));
    }
}

} // namespace

void setup() {
    Serial.begin(115200);
    delay(800);
    Serial.println(F("\n=== GSP EDGE NODE STARTING ==="));
    Serial.printf("[SYSTEM] Hardware Profile: %s | Sensor: %s\n", BOARD_TARGET_NAME, SENSOR_NAME);

    g_peripherals.begin();
    g_wifi.begin();
    g_sequence.begin();
    crypto::begin(); // After WiFi: key generation needs the radio-backed hardware RNG.
    g_peripherals.setCommandHandler(handleCryptoCommand);

    g_telemetryQueue = xQueueCreate(TELEMETRY_QUEUE_LEN, sizeof(TelemetryPacket));
    if (!g_telemetryQueue) {
        Serial.println(F("[FATAL] Failed to allocate telemetry queue"));
        for (;;) vTaskDelay(pdMS_TO_TICKS(1000));
    }

    xTaskCreatePinnedToCore(sensingTask, "SenseTask", 12288, nullptr, 2, nullptr, 0);
    xTaskCreatePinnedToCore(networkTask, "NetTask",  10240, nullptr, 1, nullptr, 1);
}

void loop() {
    vTaskDelete(nullptr);
}
