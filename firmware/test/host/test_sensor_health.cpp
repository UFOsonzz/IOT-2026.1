#include "sensor_health.h"
#include <cassert>
#include <cstdio>

using gsp::SensorHealth;
using gsp::SensorState;

static constexpr uint32_t FAULT_MS = 5000, OK_MS = 10000, TICK_MS = 10;

// Feeds a constant reading for `durationMs`; returns the state at the end.
static SensorState feed(SensorHealth& health, uint32_t& now, bool ok, uint32_t durationMs) {
    SensorState state = SensorState::UNKNOWN;
    for (uint32_t t = 0; t <= durationMs; t += TICK_MS) state = health.update(ok, now + t);
    now += durationMs + TICK_MS;
    return state;
}

int main() {
    uint32_t now = 1000;
    SensorHealth unplugged(FAULT_MS, OK_MS);
    assert(feed(unplugged, now, false, 4900) == SensorState::UNKNOWN); // Never OK before a good reading.
    assert(feed(unplugged, now, false, 200) == SensorState::FAULT);
    std::puts("PASS sensor health: rebooting without a sensor never reports OK");

    SensorHealth health(FAULT_MS, OK_MS);
    assert(feed(health, now, true, 9900) == SensorState::UNKNOWN);
    assert(feed(health, now, true, 200) == SensorState::OK);
    assert(feed(health, now, false, 2000) == SensorState::OK);   // One failed cycle is not a fault.
    assert(feed(health, now, true, 100) == SensorState::OK);
    assert(feed(health, now, false, 4900) == SensorState::OK);   // The good reading restarted the count.
    assert(feed(health, now, false, 200) == SensorState::FAULT);
    std::puts("PASS sensor health: single failures ignored, sustained failure reported");

    assert(feed(health, now, true, 9900) == SensorState::FAULT);
    assert(feed(health, now, false, 2000) == SensorState::FAULT); // A loose wire is not a recovery.
    assert(feed(health, now, true, 9900) == SensorState::FAULT);
    assert(feed(health, now, true, 200) == SensorState::OK);
    std::puts("PASS sensor health: recovery needs a longer stable period");

    now = 0xfffff000UL;
    SensorHealth rollover(FAULT_MS, OK_MS);
    assert(feed(rollover, now, false, 4900) == SensorState::UNKNOWN);
    assert(feed(rollover, now, false, 200) == SensorState::FAULT);
    std::puts("PASS sensor health: millis rollover");
}
