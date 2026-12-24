#pragma once

#include "telemetry_csv.h"
#include <cassert>
#include <cstring>
#include <string>

inline TelemetryPacket packet(uint32_t seq, float temp = 4.25f) {
    TelemetryPacket p = {};
    std::strcpy(p.device_id, "GSP-TRUCK-01");
    p.seq_no = seq;
    p.ts_rtc = 1761526800u + seq * 10;
    p.temp_c = temp;
    p.hum_pct = 62.5f;
    p.bat_v = 4.12f;
    p.alert_code = temp > 8 ? 1 : 0;
    std::memset(p.sha256_hash, 'a', 64);
    std::strcpy(p.ecdsa_sig, "3006020101020101");
    return p;
}

inline std::string csvLine(const TelemetryPacket& p) {
    char line[gsp::TELEMETRY_CSV_MAX_LINE];
    assert(gsp::encodeTelemetryCsv(p, line, sizeof(line)) > 0);
    return line;
}
