#include "sequence_store.h"
#include "app_config.h"

namespace {
constexpr char NVS_NAMESPACE[] = "gsp_seq";
constexpr char NVS_KEY_LAST[]  = "last";
}

void SequenceStore::begin() {
    if (!prefs_.begin(NVS_NAMESPACE, false)) {
        Serial.println(F("[SEQ ERROR] NVS unavailable; seq_no will restart after reboot"));
    }
    last_ = prefs_.getUInt(NVS_KEY_LAST, SEQUENCE_INITIAL);
    Serial.printf("[SEQ] Resuming after seq_no=%lu\n", static_cast<unsigned long>(last_));
}

// Written before the number is used: losing power here can skip a number but never reuse one.
// NVS wear levelling spreads one 32-byte entry per 10 s sample over the 20KB partition, which
// stays within the rated 100k erase cycles for more than 10 years.
uint32_t SequenceStore::next() {
    ++last_;
    if (prefs_.putUInt(NVS_KEY_LAST, last_) == 0) {
        Serial.printf("[SEQ ERROR] Could not persist seq_no=%lu\n", static_cast<unsigned long>(last_));
    }
    return last_;
}
