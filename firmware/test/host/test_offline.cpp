#include "offline_buffer.h"
#include "packet_fixture.h"
#include <SD.h>
#include <cstdio>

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

int main() {
    testAppend();
    testPowerLossMidWrite();
    testCardRemoval();
}
