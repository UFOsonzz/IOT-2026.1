#pragma once

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "app_types.h"

// CSV codec for the MicroSD offline buffer. Pure C++ so it can be unit-tested on the host.
namespace gsp {

constexpr char   TELEMETRY_CSV_HEADER[]  = "device_id,seq_no,ts_rtc,temp_c,hum_pct,bat_v,alert_code,sha256_hash,ecdsa_sig";
constexpr size_t TELEMETRY_CSV_MAX_LINE  = 384;
constexpr size_t TELEMETRY_CSV_FIELDS    = 9;

// Returns the line length without newline, or 0 if the record does not fit.
inline size_t encodeTelemetryCsv(const TelemetryPacket& pkt, char* out, size_t capacity) {
    const int len = snprintf(out, capacity, "%s,%lu,%lu,%.2f,%.2f,%.2f,%u,%s,%s",
                             pkt.device_id,
                             static_cast<unsigned long>(pkt.seq_no),
                             static_cast<unsigned long>(pkt.ts_rtc),
                             pkt.temp_c, pkt.hum_pct, pkt.bat_v, pkt.alert_code,
                             pkt.sha256_hash, pkt.ecdsa_sig);
    return (len > 0 && static_cast<size_t>(len) < capacity) ? static_cast<size_t>(len) : 0;
}

namespace csv_detail {

inline bool parseUint(const char* text, uint32_t maxValue, uint32_t& out) {
    if (*text < '0' || *text > '9') return false;
    char* end;
    const unsigned long long value = strtoull(text, &end, 10);
    if (*end || value > maxValue) return false;
    out = static_cast<uint32_t>(value);
    return true;
}

inline bool parseFloat(const char* text, float& out) {
    char* end;
    out = strtof(text, &end);
    return end != text && !*end && isfinite(out);
}

// Whitelisting token characters keeps a hand-edited card from injecting JSON metacharacters.
template <size_t N>
inline bool copyToken(const char* text, char (&out)[N]) {
    const size_t len = strlen(text);
    if (len == 0 || len >= N) return false;
    for (const char* p = text; *p; ++p) {
        const bool allowed = (*p >= '0' && *p <= '9') || (*p >= 'a' && *p <= 'z')
                          || (*p >= 'A' && *p <= 'Z') || *p == '-' || *p == '_';
        if (!allowed) return false;
    }
    memcpy(out, text, len + 1);
    return true;
}

// The signature is the last column, so a line cut by power loss ends inside it. DER carries its
// own length ("30 <len> ..."), which tells a complete signature from a cut one.
inline bool isCompleteSignature(const char* text) {
    if (strcmp(text, UNSIGNED_SIGNATURE) == 0) return true;
    const size_t len = strlen(text);
    if (len < 4 || strncmp(text, "30", 2) != 0) return false;
    if (strspn(text, "0123456789abcdef") != len) return false;
    const char lengthByte[] = {text[2], text[3], '\0'};
    return len == 4 + 2 * strtoul(lengthByte, nullptr, 16);
}

} // namespace csv_detail

// Only the format is validated here. A well-formed line whose values were edited is still
// decoded on purpose: the backend must receive it and flag it as TAMPERED.
inline bool decodeTelemetryCsv(const char* line, TelemetryPacket& out) {
    char copy[TELEMETRY_CSV_MAX_LINE];
    const size_t len = strlen(line);
    if (len == 0 || len >= sizeof(copy)) return false;
    memcpy(copy, line, len + 1);

    char* fields[TELEMETRY_CSV_FIELDS];
    size_t count = 0;
    fields[count++] = copy;
    for (char* p = copy; *p; ++p) {
        if (*p != ',') continue;
        if (count == TELEMETRY_CSV_FIELDS) return false;
        *p = '\0';
        fields[count++] = p + 1;
    }
    if (count != TELEMETRY_CSV_FIELDS) return false;

    using namespace csv_detail;
    TelemetryPacket pkt = {};
    uint32_t alert = 0;
    const bool ok = copyToken(fields[0], pkt.device_id)
        && parseUint(fields[1], UINT32_MAX, pkt.seq_no)
        && parseUint(fields[2], UINT32_MAX, pkt.ts_rtc)
        && parseFloat(fields[3], pkt.temp_c)
        && parseFloat(fields[4], pkt.hum_pct)
        && parseFloat(fields[5], pkt.bat_v)
        && parseUint(fields[6], UINT8_MAX, alert)
        && copyToken(fields[7], pkt.sha256_hash) && strlen(pkt.sha256_hash) == 64
        && copyToken(fields[8], pkt.ecdsa_sig) && isCompleteSignature(pkt.ecdsa_sig);
    if (!ok) return false;

    pkt.alert_code = static_cast<uint8_t>(alert);
    out = pkt;
    return true;
}

} // namespace gsp
