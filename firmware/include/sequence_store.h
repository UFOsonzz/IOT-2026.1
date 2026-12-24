#pragma once

#include <Arduino.h>
#include <Preferences.h>

// Packet counter persisted in NVS so it never restarts after a power cut.
// Must be used from a single task context (Core 0).
class SequenceStore {
public:
    void begin();
    uint32_t next();

private:
    Preferences prefs_;
    uint32_t last_ = 0;
};
