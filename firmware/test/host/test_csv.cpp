#include "packet_fixture.h"
#include <cmath>
#include <cstdio>

static void testCsvCodec() {
    const std::string line = csvLine(packet(1042));
    assert(line == "GSP-TRUCK-01,1042,1761537220,4.25,62.50,4.12,0," + std::string(64, 'a') + ",3006020101020101");

    TelemetryPacket out;
    assert(gsp::decodeTelemetryCsv(line.c_str(), out));
    assert(out.seq_no == 1042 && out.ts_rtc == 1761537220u && csvLine(out) == line);

    // The signature covers "%.2f" text, so every storable value must survive the round trip.
    for (int centi = -4000; centi <= 12500; ++centi) {
        const TelemetryPacket p = packet(1, roundf(static_cast<float>(centi)) / 100.0f);
        assert(gsp::decodeTelemetryCsv(csvLine(p).c_str(), out) && csvLine(out) == csvLine(p));
    }

    char tiny[20];
    assert(gsp::encodeTelemetryCsv(packet(1), tiny, sizeof(tiny)) == 0);
    std::puts("PASS CSV codec: exact layout, lossless -40..125C round trip, overflow rejected");
}

// A cut copy that decoded would reach the database first and shadow the intact record.
static void testEveryTruncationIsRejected() {
    TelemetryPacket out;
    TelemetryPacket unsignedPacket = packet(1);
    std::strcpy(unsignedPacket.ecdsa_sig, "UNSIGNED");
    for (const TelemetryPacket& p : {packet(1), unsignedPacket}) {
        const std::string line = csvLine(p);
        assert(gsp::decodeTelemetryCsv(line.c_str(), out));
        for (size_t len = 0; len < line.size(); ++len) {
            assert(!gsp::decodeTelemetryCsv(line.substr(0, len).c_str(), out));
        }
    }
    std::puts("PASS CSV codec: a line cut at any byte is rejected");
}

static void testCsvRejectsMalformed() {
    const std::string hash(64, 'a');
    const std::string bad[] = {
        "", gsp::TELEMETRY_CSV_HEADER, "GSP-TRUCK-01,1042,17615",
        "D,1,2,4.25,62.50,4.12,0," + hash,                 // Missing signature.
        "D,1,2,4.25,62.50,4.12,0," + hash + ",ab,extra",   // Extra column.
        "D,-1,2,4.25,62.50,4.12,0," + hash + ",ab",
        "D,4294967296,2,4.25,62.50,4.12,0," + hash + ",ab",
        "D,1,2,nan,62.50,4.12,0," + hash + ",ab",
        "D,1,2,4.2x,62.50,4.12,0," + hash + ",ab",
        "D,1,2,4.25,62.50,4.12,256," + hash + ",ab",
        "D,1,2,4.25,62.50,4.12,0,abc,ab",                  // Short hash.
        "D\"x,1,2,4.25,62.50,4.12,0," + hash + ",ab",      // JSON metacharacter.
        std::string(500, 'x'),
    };
    TelemetryPacket out = packet(7);
    for (const auto& line : bad) assert(!gsp::decodeTelemetryCsv(line.c_str(), out));
    assert(out.seq_no == 7); // Output untouched on failure.
    std::puts("PASS CSV codec: truncated, extra, out-of-range, NaN and injected fields rejected");
}

int main() {
    testCsvCodec();
    testEveryTruncationIsRejected();
    testCsvRejectsMalformed();
}
