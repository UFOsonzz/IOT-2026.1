#include "telemetry_uplink.h"

bool TelemetryUplink::deliver(const TelemetryPacket& pkt) {
    if (mqtt_.isConnected() && mqtt_.publishTelemetry(pkt)) return true;
    if (!buffer_.append(pkt)) return false;

    Serial.printf("[SD] Offline record buffered | seq=%lu\n", static_cast<unsigned long>(pkt.seq_no));
    return true;
}
