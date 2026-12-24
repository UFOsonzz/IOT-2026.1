#include "sequence_store.h"
#include "app_config.h"
#include <cassert>
#include <cstdio>

uint32_t mockMillis = 1000;
time_t mockUtc = 0;
int mockPins[40], mockModes[40];
void (*mockInterrupts[40])() = {};
MockSerial Serial;
MockNvs mockNvs;

int main() {
    uint32_t last = 0;
    {
        SequenceStore store;
        store.begin();
        assert(store.next() == SEQUENCE_INITIAL + 1);
        for (int i = 0; i < 500; ++i) last = store.next();
    }
    for (int reboot = 0; reboot < 5; ++reboot) {
        SequenceStore store;
        store.begin();
        assert(store.next() == last + 1); // No gap and no reuse.
        ++last;
    }
    std::puts("PASS seq_no: continues exactly across reboots");

    mockNvs.writable = false;
    SequenceStore degraded;
    degraded.begin();
    assert(degraded.next() == last + 1 && degraded.next() == last + 2);
    assert(Serial.output.find("[SEQ ERROR]") != std::string::npos);
    std::puts("PASS seq_no: NVS write failure is reported and measuring continues");
}
