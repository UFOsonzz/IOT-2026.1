#pragma once

#include <Arduino.h>
#include "app_config.h"
#include "app_types.h"

// Append-only CSV journal on the MicroSD card plus a byte offset of the last synced record.
// Records are never erased so the card can be reconciled against the database. Must be used from a single task context (Core 1).
class OfflineBuffer {
public:
    void begin();
    void maintain();
    bool isReady() const { return ready_; }
    bool append(const TelemetryPacket& pkt);

    enum class ReadResult : uint8_t { RECORD, EMPTY, IO_ERROR };

    // Reads the oldest unsynced record without consuming it; unreadable lines are skipped.
    ReadResult peek(TelemetryPacket& out);
    // Marks the last peeked record as acknowledged. Call saveOffset() to persist.
    void commit();
    bool saveOffset();
    uint32_t pendingBytes() const { return ready_ ? size_ - offset_ : 0; }

private:
    bool mount();
    bool prepareJournal();
    void loadOffset();
    bool skipDamagedSector();
    void fail(const char* reason);
    // Counts a failed read; true while the card should stay mounted and be read again.
    bool shouldRetryRead();

    bool ready_ = false;
    bool appendable_ = false; // False while a torn last line could not be terminated.
    uint32_t lastMountMs_ = 0;
    uint32_t remountDelayMs_ = SD_REMOUNT_MS;
    uint32_t failedMounts_ = 0;
    bool workedSinceMount_ = false; // A record was read or written since the last mount.
    uint8_t readFailures_ = 0;      // Consecutive failed reads on the mounted card.
    uint32_t size_ = 0;
    uint32_t offset_ = 0;
    uint32_t savedOffset_ = 0;
    uint32_t peekedEnd_ = 0;
    uint32_t lastSaveFailMs_ = 0;
    bool saveFailed_ = false;
    uint32_t stuckOffset_ = 0;
    uint8_t stuckReads_ = 0;
};
