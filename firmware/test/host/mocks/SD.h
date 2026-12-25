#pragma once
#include <map>
#include <memory>
#include <string>
#include "Arduino.h"
#include "SPI.h"

#define FILE_READ   "r"
#define FILE_WRITE  "w"
#define FILE_APPEND "a"

// In-memory FAT stand-in. `writeBudget` cuts writes short to emulate power loss or a full card.
class MockSD;

class File {
public:
    File() = default;
    File(MockSD* sd, std::string path, bool writable, size_t pos)
        : sd_(sd), path_(std::move(path)), writable_(writable), pos_(pos) {}
    operator bool() const { return sd_ != nullptr; }
    size_t write(const uint8_t* bytes, size_t len);
    int read();
    size_t size() const;
    size_t position() const { return pos_; }
    bool seek(uint32_t pos);
    void flush() {}
    void close() { sd_ = nullptr; }

private:
    MockSD* sd_ = nullptr;
    std::string path_;
    bool writable_ = false;
    size_t pos_ = 0;
};

class MockSD {
public:
    std::map<std::string, std::string> files;
    bool inserted = true, mounted = false;
    long writeBudget = -1; // -1: unlimited
    int mountAttempts = 0;
    size_t badFrom = 0, badTo = 0; // Unreadable byte range (damaged sectors).
    int failReads = 0;             // The next N reads fail, then the card works again (glitch).

    bool begin(int, MockSPI&, uint32_t) { ++mountAttempts; return mounted = inserted; }
    void end() { mounted = false; }
    bool usable() const { return mounted && inserted; }
    bool exists(const char* path) { return usable() && files.count(path); }
    bool remove(const char* path) { return usable() && files.erase(path) > 0; }
    bool rename(const char* from, const char* to) {
        if (!exists(from) || exists(to)) return false; // FatFs refuses to overwrite.
        files[to] = files[from];
        files.erase(from);
        return true;
    }
    File open(const char* path, const char* mode) {
        if (!usable()) return File();
        if (*mode == 'r') return files.count(path) ? File(this, path, false, 0) : File();
        if (*mode == 'w') files[path].clear();
        return File(this, path, true, files[path].size());
    }
};
extern MockSD SD;

inline size_t File::write(const uint8_t* bytes, size_t len) {
    if (!sd_ || !writable_ || !sd_->usable()) return 0;
    if (sd_->writeBudget >= 0) {
        len = std::min(len, static_cast<size_t>(sd_->writeBudget));
        sd_->writeBudget -= len;
    }
    sd_->files[path_].append(reinterpret_cast<const char*>(bytes), len);
    pos_ += len;
    return len;
}
inline int File::read() {
    if (!sd_ || !sd_->usable()) return -1;
    if (sd_->failReads > 0) { --sd_->failReads; return -1; }
    const std::string& data = sd_->files[path_];
    if (pos_ >= sd_->badFrom && pos_ < sd_->badTo) return -1;
    return pos_ < data.size() ? static_cast<uint8_t>(data[pos_++]) : -1;
}
inline size_t File::size() const { return sd_ && sd_->usable() ? sd_->files[path_].size() : 0; }
inline bool File::seek(uint32_t pos) {
    if (!sd_ || pos > size()) return false;
    pos_ = pos;
    return true;
}
