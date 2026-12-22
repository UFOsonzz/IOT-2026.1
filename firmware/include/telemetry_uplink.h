#pragma once

#include "app_types.h"
#include "mqtt_service.h"
#include "offline_buffer.h"

// Store-and-forward policy: a packet is released only once the broker or the card holds it.
class TelemetryUplink {
public:
    TelemetryUplink(MqttService& mqtt, OfflineBuffer& buffer) : mqtt_(mqtt), buffer_(buffer) {}

    bool deliver(const TelemetryPacket& pkt);

private:
    MqttService& mqtt_;
    OfflineBuffer& buffer_;
};
