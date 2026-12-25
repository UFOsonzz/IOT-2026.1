#pragma once

#include <Arduino.h>
#include <Preferences.h>
#include <WebServer.h>
#include <Ticker.h>
#include <WiFi.h>
#include <atomic>
#include "app_config.h"
#include "press_classifier.h"

enum class NetMode : uint8_t {
    AP_PORTAL = 0,
    STA_CONNECTED = 1,
    STA_CONNECTING = 2
};

class WifiManager {
public:
    void begin();
    void run();
    void setAlertLedOverride(bool active);
    bool canSendData() const;
    String getTargetIP();
    void invalidateCache();
    String getCurrentOptionName() const;

    // Event & timer callbacks
    void onWiFiEvent(WiFiEvent_t event);
    void onStatusTick();

private:
    void setupWifi();
    void setupWebServer();
    void updateStatusLed();
    void handleBootButton();
    void toggleWifiLink();
    void resetWifiConfig();
    String discoverServerViaUDP();
    void toggleLed(uint32_t intervalMs);

    WebServer webServer_{80};
    Ticker ledTicker_;
    Preferences prefs_;

    String ssid_;
    String password_;
    String connMode_ = "opt1";
    String discoveredServerIP_;

    // Sampled by the ticker, so a blocked network task can neither miss nor stretch a press.
    gsp::PressClassifier bootButton_{BUTTON_DEBOUNCE_MS, WIFI_TOGGLE_PRESS_MAX_MS, WIFI_RESET_HOLD_MS};
    std::atomic<gsp::PressEvent> pendingPress_{gsp::PressEvent::NONE};
    std::atomic<bool> linkCutByUser_{false}; // Not persisted: a reboot always reconnects.
    uint32_t lastBlinkMs_ = 0;
    volatile NetMode netMode_ = NetMode::AP_PORTAL;
    volatile bool alertLedOverride_ = false;
};