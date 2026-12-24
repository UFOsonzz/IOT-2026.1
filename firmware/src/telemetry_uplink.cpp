#include "telemetry_uplink.h"

bool TelemetryUplink::deliver(const TelemetryPacket& pkt) {
    if (mqtt_.isConnected() && mqtt_.publishTelemetry(pkt)) return true;
    if (!buffer_.append(pkt)) return false;

    Serial.printf("[SD] Offline record buffered | seq=%lu\n", static_cast<unsigned long>(pkt.seq_no));
    return true;
}

size_t TelemetryUplink::syncBacklog(size_t maxRecords) {
    size_t sent = 0;
    TelemetryPacket pkt;
    while (sent < maxRecords && mqtt_.isConnected()
           && buffer_.peek(pkt) == OfflineBuffer::ReadResult::RECORD) {
        pkt.is_backfill = true;
        if (!mqtt_.publishTelemetry(pkt)) break;
        buffer_.commit();
        ++sent;
    }
    // Losing this write only resends the batch; the database ignores duplicates.
    buffer_.saveOffset();

    if (sent > 0) {
        Serial.printf("[AUTO-SYNC] %u records sent | %lu bytes left\n", static_cast<unsigned>(sent),
                      static_cast<unsigned long>(buffer_.pendingBytes()));
    }
    return sent;
}
