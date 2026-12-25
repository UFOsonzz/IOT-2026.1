#pragma once

#include <stdint.h>

namespace gsp {

enum class SensorState : uint8_t { UNKNOWN, OK, FAULT };

// Turns the per-measurement result into a state worth reporting to the server. A loose wire
// alternates between good and bad readings, so OK needs a longer stable period than FAULT.
// Starts as UNKNOWN: rebooting with the sensor unplugged must not look like a recovery.
class SensorHealth {
public:
    SensorHealth(uint32_t faultHoldMs, uint32_t okHoldMs) : faultHoldMs_(faultHoldMs), okHoldMs_(okHoldMs) {}

    SensorState update(bool readingOk, uint32_t now) {
        const SensorState observed = readingOk ? SensorState::OK : SensorState::FAULT;
        if (observed != observed_) {
            observed_ = observed;
            observedSince_ = now;
        }
        if (now - observedSince_ >= (readingOk ? okHoldMs_ : faultHoldMs_)) state_ = observed;
        return state_;
    }

private:
    const uint32_t faultHoldMs_;
    const uint32_t okHoldMs_;
    SensorState state_ = SensorState::UNKNOWN;
    SensorState observed_ = SensorState::UNKNOWN;
    uint32_t observedSince_ = 0;
};

} // namespace gsp
