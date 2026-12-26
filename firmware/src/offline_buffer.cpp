#include "offline_buffer.h"
#include <SD.h>
#include <SPI.h>
#include "telemetry_csv.h"

namespace {

constexpr char JOURNAL_PATH[]    = "/gsp_buffer.csv";
constexpr char OFFSET_PATH[]     = "/gsp_sync.txt";
constexpr char OFFSET_TMP_PATH[] = "/gsp_sync.tmp";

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

// Accepts only "<digits>\n", so a value truncated by power loss is never trusted.
bool readOffsetFile(const char* path, uint32_t& offset) {
    if (!SD.exists(path)) return false;
    File file = SD.open(path, FILE_READ);
    if (!file) return false;

    uint64_t value = 0;
    size_t digits = 0;
    int c;
    while ((c = file.read()) >= '0' && c <= '9' && digits < 10) {
        value = value * 10 + (c - '0');
        ++digits;
    }
    file.close();
    if (digits == 0 || c != '\n' || value > UINT32_MAX) return false;
    offset = static_cast<uint32_t>(value);
    return true;
}

// Reads one newline-terminated line. Overlong lines are consumed but reported as empty text.
// Returns the bytes consumed, or 0 when no complete line is available.
size_t readLine(File& file, char* line, size_t capacity) {
    size_t consumed = 0, len = 0;
    int c;
    while ((c = file.read()) >= 0) {
        ++consumed;
        if (c == '\n') {
            line[len < capacity ? len : 0] = '\0';
            return consumed;
        }
        if (len < capacity) line[len++] = static_cast<char>(c);
    }
    return 0;
}

} // namespace

void OfflineBuffer::begin() {
    SPI.begin(PIN_SD_SCK, PIN_SD_MISO, PIN_SD_MOSI, PIN_SD_CS);
    if (!mount()) {
        Serial.println(F("[SD] No card; offline records are held in RAM only"));
    }
}

void OfflineBuffer::maintain() {
    if (!ready_ && millis() - lastMountMs_ >= remountDelayMs_) mount();
}

bool OfflineBuffer::mount() {
    const uint32_t startMs = millis();
    const bool cardFound = SD.begin(PIN_SD_CS, SPI, SD_SPI_HZ);
    ready_ = cardFound && prepareJournal();
    workedSinceMount_ = false;
    readFailures_ = 0;
    if (ready_) {
        failedMounts_ = 0;
        Serial.printf("[SD] Ready | journal=%lu bytes, unsynced=%lu bytes\n",
                      static_cast<unsigned long>(size_), static_cast<unsigned long>(pendingBytes()));
    } else {
        SD.end();
        Serial.printf("[SD ERROR] Mount failed (attempt %lu, %lu ms): %s\n",
                      static_cast<unsigned long>(++failedMounts_),
                      static_cast<unsigned long>(millis() - startMs),
                      cardFound ? "journal unusable" : "card not responding or not FAT32");
    }
    // Timed from the end of the attempt: a slow failure must not leave Core 1 only remounting.
    lastMountMs_ = millis();
    remountDelayMs_ = SD_REMOUNT_MS;
    return ready_;
}

// Creates the header, or terminates a line left half-written by a power cut so that the
// next record starts on a clean line. A card that cannot be written is still drained.
bool OfflineBuffer::prepareJournal() {
    if (!fileSize(JOURNAL_PATH, size_)) return false;
    appendable_ = true;

    if (size_ == 0) {
        const String header = String(gsp::TELEMETRY_CSV_HEADER) + "\n";
        if (!appendText(JOURNAL_PATH, header.c_str(), header.length())) return false;
    } else {
        char last;
        if (!byteAt(JOURNAL_PATH, size_ - 1, last)) return false;
        if (last != '\n') {
            Serial.println(F("[SD] Repairing half-written record"));
            appendable_ = appendText(JOURNAL_PATH, "\n", 1);
        }
    }
    if (!fileSize(JOURNAL_PATH, size_) || size_ == 0) return false;
    loadOffset();
    return true;
}

// An offset that does not point at the start of a line belongs to another journal: restart
// from the first record, since the database drops duplicates.
void OfflineBuffer::loadOffset() {
    const auto startsLine = [this](uint32_t position) {
        char previous = '\0';
        return position > 0 && position <= size_
            && byteAt(JOURNAL_PATH, position - 1, previous) && previous == '\n';
    };

    uint32_t start = sizeof(gsp::TELEMETRY_CSV_HEADER); // Header text plus its newline.
    if (!startsLine(start)) start = 0;

    uint32_t stored = 0;
    bool found = readOffsetFile(OFFSET_PATH, stored);
    if (!found && readOffsetFile(OFFSET_TMP_PATH, stored)) {
        // Finish the swap interrupted by a power cut, before the next save reuses the temp file.
        found = true;
        if (SD.exists(OFFSET_PATH)) SD.remove(OFFSET_PATH);
        SD.rename(OFFSET_TMP_PATH, OFFSET_PATH);
    }
    if (found) {
        if (startsLine(stored)) start = stored;
        else Serial.println(F("[SD] Sync offset does not match journal; resending all"));
    }
    offset_ = savedOffset_ = peekedEnd_ = start;
}

void OfflineBuffer::fail(const char* reason) {
    Serial.printf("[SD ERROR] %s; card unmounted, retrying\n", reason);
    ready_ = false;
    SD.end();
    lastMountMs_ = millis();
    // The quick retry is only for a card that was working, so a dying one cannot loop on it.
    remountDelayMs_ = workedSinceMount_ ? SD_FIRST_REMOUNT_MS : SD_REMOUNT_MS;
}

bool OfflineBuffer::shouldRetryRead() {
    if (++readFailures_ >= SD_READ_ATTEMPTS) return false;
    Serial.printf("[SD] Read failed at byte %lu (%u/%u); retrying\n",
                  static_cast<unsigned long>(offset_), readFailures_, SD_READ_ATTEMPTS);
    return true;
}

bool OfflineBuffer::append(const TelemetryPacket& pkt) {
    if (!ready_) return false;
    if (!appendable_) {
        fail("Last line cannot be repaired");
        return false;
    }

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
    workedSinceMount_ = true;
    return true;
}

// Moves past an unreadable sector to the next readable one; the partial line found there is
// rejected by the decoder. Refuses when nothing nearby is readable: that is a failing card.
bool OfflineBuffer::skipDamagedSector() {
    uint32_t position = offset_;
    for (uint8_t i = 0; i < SD_MAX_SKIP_SECTORS; ++i) {
        position = (position / SD_SECTOR_BYTES + 1) * SD_SECTOR_BYTES;
        if (position >= size_) return false;
        char ignored;
        if (!byteAt(JOURNAL_PATH, position, ignored)) continue;
        Serial.printf("[SD ERROR] Damaged area skipped: bytes %lu-%lu\n",
                      static_cast<unsigned long>(offset_), static_cast<unsigned long>(position));
        offset_ = peekedEnd_ = position;
        return true;
    }
    return false;
}

OfflineBuffer::ReadResult OfflineBuffer::peek(TelemetryPacket& out) {
    if (!ready_) return ReadResult::IO_ERROR;
    if (offset_ >= size_) return ReadResult::EMPTY;

    File file = SD.open(JOURNAL_PATH, FILE_READ);
    if (!file || !file.seek(offset_)) {
        if (shouldRetryRead()) return ReadResult::IO_ERROR;
        fail("Journal cannot be opened");
        return ReadResult::IO_ERROR;
    }

    char line[gsp::TELEMETRY_CSV_MAX_LINE];
    while (offset_ < size_) {
        const size_t consumed = readLine(file, line, sizeof(line));
        if (consumed == 0) {
            const bool reachedEnd = file.position() >= size_;
            file.close();
            if (reachedEnd) return ReadResult::EMPTY; // Torn last line on a write-protected card.

            // Not counted as stuck: only failures that survive a remount may skip a sector.
            if (shouldRetryRead()) return ReadResult::IO_ERROR;
            stuckReads_ = (offset_ == stuckOffset_) ? stuckReads_ + 1 : 1;
            stuckOffset_ = offset_;
            if (stuckReads_ >= SD_MAX_READ_RETRIES) {
                stuckReads_ = 0;
                if (skipDamagedSector()) return ReadResult::IO_ERROR; // Next call continues there.
            }
            fail("Journal read failed");
            return ReadResult::IO_ERROR;
        }
        if (gsp::decodeTelemetryCsv(line, out)) {
            peekedEnd_ = offset_ + consumed;
            readFailures_ = 0;
            workedSinceMount_ = true;
            file.close();
            return ReadResult::RECORD;
        }
        if (strcmp(line, gsp::TELEMETRY_CSV_HEADER) != 0) {
            Serial.printf("[SD ERROR] Unreadable record skipped at byte %lu\n",
                          static_cast<unsigned long>(offset_));
        }
        offset_ += consumed;
        peekedEnd_ = offset_;
    }
    file.close();
    return ReadResult::EMPTY;
}

void OfflineBuffer::commit() {
    offset_ = peekedEnd_;
}

// The new value is complete in the temporary file before the old one is removed, so one valid
// copy exists at every instant. A failed write keeps the card mounted and the offset in RAM:
// unmounting would reload the old offset and resend the same records forever.
bool OfflineBuffer::saveOffset() {
    if (!ready_) return false;
    if (offset_ == savedOffset_) return true;
    if (saveFailed_ && millis() - lastSaveFailMs_ < SD_OFFSET_RETRY_MS) return false;

    char text[16];
    const int len = snprintf(text, sizeof(text), "%lu\n", static_cast<unsigned long>(offset_));
    if (SD.exists(OFFSET_TMP_PATH)) SD.remove(OFFSET_TMP_PATH);
    const bool saved = appendText(OFFSET_TMP_PATH, text, len)
        && (!SD.exists(OFFSET_PATH) || SD.remove(OFFSET_PATH))
        && SD.rename(OFFSET_TMP_PATH, OFFSET_PATH);
    saveFailed_ = !saved;
    if (!saved) {
        lastSaveFailMs_ = millis();
        Serial.println(F("[SD ERROR] Sync offset not saved; keeping it in RAM"));
        return false;
    }
    savedOffset_ = offset_;
    return true;
}
