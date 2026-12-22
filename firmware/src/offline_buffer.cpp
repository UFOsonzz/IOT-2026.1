#include "offline_buffer.h"
#include <SD.h>
#include <SPI.h>
#include "telemetry_csv.h"

namespace {

constexpr char JOURNAL_PATH[] = "/gsp_buffer.csv";

bool appendText(const char* path, const char* text, size_t len) {
    File file = SD.open(path, FILE_APPEND);
    if (!file) return false;
    const size_t written = file.write(reinterpret_cast<const uint8_t*>(text), len);
    file.close();
    return written == len;
}

// Returns false on I/O error; a missing file reports size 0.
bool fileSize(const char* path, uint32_t& size) {
    size = 0;
    if (!SD.exists(path)) return true;
    File file = SD.open(path, FILE_READ);
    if (!file) return false;
    size = file.size();
    file.close();
    return true;
}

bool byteAt(const char* path, uint32_t position, char& out) {
    File file = SD.open(path, FILE_READ);
    if (!file) return false;
    const int value = file.seek(position) ? file.read() : -1;
    file.close();
    out = static_cast<char>(value);
    return value >= 0;
}

} // namespace

void OfflineBuffer::begin() {
    SPI.begin(PIN_SD_SCK, PIN_SD_MISO, PIN_SD_MOSI, PIN_SD_CS);
    if (!mount()) {
        Serial.println(F("[SD] No card; offline records are held in RAM only"));
    }
}

void OfflineBuffer::maintain() {
    if (!ready_ && millis() - lastMountMs_ >= SD_REMOUNT_MS) mount();
}

bool OfflineBuffer::mount() {
    lastMountMs_ = millis();
    ready_ = SD.begin(PIN_SD_CS, SPI, SD_SPI_HZ) && prepareJournal();
    if (ready_) {
        Serial.printf("[SD] Ready | journal=%lu bytes\n", static_cast<unsigned long>(size_));
    } else {
        SD.end();
    }
    return ready_;
}

// Creates the header, or terminates a line left half-written by a power cut so that the
// next record starts on a clean line.
bool OfflineBuffer::prepareJournal() {
    if (!fileSize(JOURNAL_PATH, size_)) return false;

    if (size_ == 0) {
        const String header = String(gsp::TELEMETRY_CSV_HEADER) + "\n";
        if (!appendText(JOURNAL_PATH, header.c_str(), header.length())) return false;
    } else {
        char last;
        if (!byteAt(JOURNAL_PATH, size_ - 1, last)) return false;
        if (last != '\n') {
            Serial.println(F("[SD] Repairing half-written record"));
            if (!appendText(JOURNAL_PATH, "\n", 1)) return false;
        }
    }
    return fileSize(JOURNAL_PATH, size_) && size_ > 0;
}

void OfflineBuffer::fail(const char* reason) {
    Serial.printf("[SD ERROR] %s; card unmounted, retrying\n", reason);
    ready_ = false;
    lastMountMs_ = millis();
    SD.end();
}

bool OfflineBuffer::append(const TelemetryPacket& pkt) {
    if (!ready_) return false;

    char line[gsp::TELEMETRY_CSV_MAX_LINE + 1];
    size_t len = gsp::encodeTelemetryCsv(pkt, line, gsp::TELEMETRY_CSV_MAX_LINE);
    if (len == 0) {
        Serial.println(F("[SD ERROR] Record does not fit in a CSV line"));
        return false;
    }
    line[len++] = '\n';

    // Confirm through the file size: a pulled card can accept buffered writes silently.
    uint32_t newSize = 0;
    if (!appendText(JOURNAL_PATH, line, len) || !fileSize(JOURNAL_PATH, newSize)
        || newSize != size_ + len) {
        fail("Append failed");
        return false;
    }
    size_ = newSize;
    return true;
}
