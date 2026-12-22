#pragma once

#include <Arduino.h>
#include "app_config.h"
#include "app_types.h"

// Append-only CSV journal on the MicroSD card. Records are never erased so the card can be
// reconciled against the database. Must be used from a single task context (Core 1).
class OfflineBuffer {
public:
    void begin();
    void maintain();
    bool isReady() const { return ready_; }
    bool append(const TelemetryPacket& pkt);

private:
    bool mount();
    bool prepareJournal();
    void fail(const char* reason);

    bool ready_ = false;
    uint32_t lastMountMs_ = 0;
    uint32_t size_ = 0;
};
