#include "offline_buffer.h"
#include "packet_fixture.h"
#include <SD.h>
#include <cstdio>
#include <vector>

uint32_t mockMillis = 1000;
time_t mockUtc = 0;
int mockPins[40], mockModes[40];
void (*mockInterrupts[40])() = {};
MockSerial Serial;
MockSPI SPI;
MockSD SD;

static const char* JOURNAL = "/gsp_buffer.csv";
static const std::string HEADER = std::string(gsp::TELEMETRY_CSV_HEADER) + "\n";

static void testAppend() {
    OfflineBuffer buffer;
    buffer.begin();
    assert(SPI.sck == 18 && SPI.miso == 19 && SPI.mosi == 23 && SPI.cs == 5);
    assert(buffer.isReady() && SD.files[JOURNAL] == HEADER);
    assert(buffer.append(packet(1)) && buffer.append(packet(2)));
    const std::string expected = HEADER + csvLine(packet(1)) + "\n" + csvLine(packet(2)) + "\n";
    assert(SD.files[JOURNAL] == expected);

    OfflineBuffer rebooted;
    rebooted.begin();
    assert(rebooted.append(packet(3)));
    assert(SD.files[JOURNAL] == expected + csvLine(packet(3)) + "\n"); // One header only.
    std::puts("PASS MicroSD journal: pins, single header, append across reboot");
}

static void testPowerLossMidWrite() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    assert(buffer.append(packet(1)));
    SD.writeBudget = 10;
    assert(!buffer.append(packet(2)) && !buffer.isReady()); // Short write is never reported as saved.
    SD.writeBudget = -1;

    OfflineBuffer rebooted;
    rebooted.begin();
    assert(rebooted.append(packet(2)));
    assert(SD.files[JOURNAL] == HEADER + csvLine(packet(1)) + "\n" + csvLine(packet(2)).substr(0, 10)
                                + "\n" + csvLine(packet(2)) + "\n");
    std::puts("PASS MicroSD journal: half-written line isolated, record retried intact");
}

static void testCardRemoval() {
    SD = MockSD();
    SD.inserted = false;
    OfflineBuffer buffer;
    buffer.begin();
    assert(!buffer.isReady() && !buffer.append(packet(1)));
    buffer.maintain();
    assert(SD.mountAttempts == 1); // Rate-limited: a missing card must not stall Core 1.
    SD.inserted = true;
    mockMillis += SD_REMOUNT_MS;
    buffer.maintain();
    assert(buffer.isReady() && buffer.append(packet(1)));
    SD.inserted = false;
    assert(!buffer.append(packet(2)) && !buffer.isReady());
    std::puts("PASS MicroSD journal: missing card, hot insert, hot removal");
}

static bool isRecord(OfflineBuffer& buffer, TelemetryPacket& out) {
    return buffer.peek(out) == OfflineBuffer::ReadResult::RECORD;
}

static void testReadAndOffset() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    TelemetryPacket out;
    assert(buffer.peek(out) == OfflineBuffer::ReadResult::EMPTY);
    for (uint32_t seq = 1; seq <= 3; ++seq) assert(buffer.append(packet(seq)));

    assert(isRecord(buffer, out) && out.seq_no == 1);
    assert(isRecord(buffer, out) && out.seq_no == 1); // Peek does not consume.
    buffer.commit();
    assert(buffer.saveOffset());

    OfflineBuffer rebooted;
    rebooted.begin();
    assert(isRecord(rebooted, out) && out.seq_no == 2); // Resumes after the acknowledged record.
    rebooted.commit();
    assert(isRecord(rebooted, out) && out.seq_no == 3);
    rebooted.commit();
    assert(rebooted.pendingBytes() == 0 && rebooted.saveOffset());
    assert(rebooted.peek(out) == OfflineBuffer::ReadResult::EMPTY);
    assert(SD.files[JOURNAL].find(csvLine(packet(1))) != std::string::npos); // Synced data is kept.
    std::puts("PASS sync offset: peek/commit, resume after reboot, synced records kept on card");
}

static void testOffsetPowerLoss() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    TelemetryPacket out;
    for (uint32_t seq = 1; seq <= 3; ++seq) assert(buffer.append(packet(seq)));
    assert(isRecord(buffer, out));
    buffer.commit();
    assert(buffer.saveOffset());
    const std::string first = SD.files["/gsp_sync.txt"];

    // Cut while the temporary file is being written: the previous offset still counts.
    assert(isRecord(buffer, out));
    buffer.commit();
    SD.writeBudget = 2;
    assert(!buffer.saveOffset());
    SD.writeBudget = -1;
    OfflineBuffer second;
    second.begin();
    assert(isRecord(second, out) && out.seq_no == 2);

    // Cut between remove and rename: the finished temporary file is used.
    SD.files["/gsp_sync.tmp"] = first;
    SD.files.erase("/gsp_sync.txt");
    OfflineBuffer third;
    third.begin();
    assert(isRecord(third, out) && out.seq_no == 2);

    // Foreign, truncated or absent offsets restart from the first record instead of losing data.
    SD.files.erase("/gsp_sync.tmp");
    for (const char* bad : {"999999\n", "150\n", "12", "abc\n", ""}) {
        SD.files["/gsp_sync.txt"] = bad;
        OfflineBuffer restarted;
        restarted.begin();
        assert(isRecord(restarted, out) && out.seq_no == 1);
    }
    std::puts("PASS sync offset: safe at every power-loss point, invalid offset resends");
}

static void testCorruptLinesSkipped() {
    SD = MockSD();
    SD.files[JOURNAL] = HEADER + "GSP-TR\n" + std::string(900, 'x') + "\n" + csvLine(packet(5)) + "\n";
    OfflineBuffer buffer;
    buffer.begin();
    TelemetryPacket out;
    assert(isRecord(buffer, out) && out.seq_no == 5);
    buffer.commit();
    assert(buffer.pendingBytes() == 0);
    std::puts("PASS sync: truncated and overlong lines skipped, following record delivered");
}

// Drains the journal the way Core 1 does, including remounts; returns the delivered seq_no list.
static std::vector<uint32_t> drain(OfflineBuffer& buffer) {
    std::vector<uint32_t> seqs;
    TelemetryPacket out;
    for (int i = 0; i < 200; ++i) {
        if (buffer.peek(out) == OfflineBuffer::ReadResult::RECORD) {
            seqs.push_back(out.seq_no);
            buffer.commit();
        }
        buffer.saveOffset();
        mockMillis += SD_REMOUNT_MS;
        buffer.maintain();
    }
    return seqs;
}

static void testReadOnlyCardStillDrains() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    for (uint32_t seq = 1; seq <= 5; ++seq) assert(buffer.append(packet(seq)));
    SD.writeBudget = 0; // Full or worn-out card: reads work, writes do not.
    assert((drain(buffer) == std::vector<uint32_t>{1, 2, 3, 4, 5})); // Each once, no resend loop.

    SD.files[JOURNAL] += "GSP-TRUCK-01,6"; // Torn tail that cannot be repaired either.
    OfflineBuffer rebooted;
    rebooted.begin();
    assert((drain(rebooted) == std::vector<uint32_t>{1, 2, 3, 4, 5}));
    assert(!rebooted.append(packet(7)));

    SD.writeBudget = -1;
    mockMillis += SD_REMOUNT_MS;
    rebooted.maintain();
    assert(rebooted.append(packet(7)));
    std::puts("PASS sync: card that cannot be written still drains once, appends resume later");
}

static void testBadSectorIsSkipped() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    for (uint32_t seq = 1; seq <= 30; ++seq) assert(buffer.append(packet(seq)));
    SD.badFrom = 1024;
    SD.badTo = 1536;
    const std::vector<uint32_t> seqs = drain(buffer);
    assert(seqs.front() == 1 && seqs.back() == 30 && seqs.size() >= 24);
    for (size_t i = 1; i < seqs.size(); ++i) assert(seqs[i] > seqs[i - 1]);
    assert(buffer.pendingBytes() == 0);

    // Everything unreadable looks like a dead card, not a bad sector: nothing is marked synced.
    SD = MockSD();
    OfflineBuffer dead;
    dead.begin();
    for (uint32_t seq = 1; seq <= 5; ++seq) assert(dead.append(packet(seq)));
    SD.badFrom = 128;
    SD.badTo = 1u << 30;
    assert(drain(dead).empty());
    SD.badTo = 0;
    mockMillis += SD_REMOUNT_MS;
    dead.maintain();
    assert(drain(dead).size() == 5);
    std::puts("PASS sync: damaged sector skipped after retries, dead card loses nothing");
}

static void testShortReadGlitchKeepsCardMounted() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    for (uint32_t seq = 1; seq <= 3; ++seq) assert(buffer.append(packet(seq)));
    TelemetryPacket out;
    SD.failReads = SD_READ_ATTEMPTS - 1;
    for (int i = 1; i < SD_READ_ATTEMPTS; ++i) {
        assert(buffer.peek(out) == OfflineBuffer::ReadResult::IO_ERROR && buffer.isReady());
    }
    assert(isRecord(buffer, out) && out.seq_no == 1); // Nothing skipped.

    // A success clears the count: separate glitches never add up to an unmount.
    SD.failReads = SD_READ_ATTEMPTS - 1;
    for (int i = 1; i < SD_READ_ATTEMPTS; ++i) assert(!isRecord(buffer, out));
    assert(buffer.isReady() && isRecord(buffer, out) && out.seq_no == 1);
    assert(SD.mountAttempts == 1);
    std::puts("PASS sync: short read glitch retried without unmounting the card");
}

static void failUntilUnmounted(OfflineBuffer& buffer) {
    TelemetryPacket out;
    SD.failReads = SD_READ_ATTEMPTS;
    for (int i = 0; i < SD_READ_ATTEMPTS; ++i) assert(!isRecord(buffer, out));
    assert(!buffer.isReady() && SD.failReads == 0);
}

static void testRemountSchedule() {
    SD = MockSD();
    OfflineBuffer buffer;
    buffer.begin();
    for (uint32_t seq = 1; seq <= 3; ++seq) assert(buffer.append(packet(seq)));

    // A card that was working is retried quickly, then at the slow interval.
    failUntilUnmounted(buffer);
    SD.inserted = false;
    mockMillis += SD_FIRST_REMOUNT_MS - 1;
    buffer.maintain();
    assert(SD.mountAttempts == 1);
    mockMillis += 1;
    buffer.maintain();
    assert(SD.mountAttempts == 2 && !buffer.isReady());
    mockMillis += SD_REMOUNT_MS - 1;
    buffer.maintain();
    assert(SD.mountAttempts == 2);
    SD.inserted = true;
    mockMillis += 1;
    buffer.maintain();
    assert(SD.mountAttempts == 3 && buffer.isReady());

    // Mounts but cannot be read: no quick retry, or Core 1 would do nothing but remount.
    failUntilUnmounted(buffer);
    mockMillis += SD_FIRST_REMOUNT_MS;
    buffer.maintain();
    assert(SD.mountAttempts == 3);
    mockMillis += SD_REMOUNT_MS - SD_FIRST_REMOUNT_MS;
    buffer.maintain();
    assert((drain(buffer) == std::vector<uint32_t>{1, 2, 3}));
    std::puts("PASS MicroSD journal: quick first remount, slow afterwards, no remount loop");
}

static void testMountFailureIsLogged() {
    SD = MockSD();
    SD.inserted = false;
    Serial.output.clear();
    OfflineBuffer buffer;
    buffer.begin();
    assert(Serial.output.find("Mount failed (attempt 1") != std::string::npos);
    assert(Serial.output.find("card not responding") != std::string::npos);
    SD.inserted = true;
    SD.writeBudget = 0; // The card answers but the journal cannot be created.
    mockMillis += SD_REMOUNT_MS;
    buffer.maintain();
    assert(Serial.output.find("Mount failed (attempt 2") != std::string::npos);
    assert(Serial.output.find("journal unusable") != std::string::npos);
    std::puts("PASS MicroSD journal: every failed mount reports its reason");
}

int main() {
    testAppend();
    testPowerLossMidWrite();
    testCardRemoval();
    testReadAndOffset();
    testOffsetPowerLoss();
    testCorruptLinesSkipped();
    testReadOnlyCardStillDrains();
    testBadSectorIsSkipped();
    testShortReadGlitchKeepsCardMounted();
    testRemountSchedule();
    testMountFailureIsLogged();
}
