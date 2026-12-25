#pragma once

#include <stdint.h>

// GPIO Pinout & Hardware Target Configuration
#if defined(CONFIG_IDF_TARGET_ESP32S3) || defined(BOARD_ESP32_S3)
// ============================================================================
// ESP32-S3 Pinout (Tránh vùng Octal Flash/PSRAM GPIO 26..32 và GPIO 34 không tồn tại)
// ============================================================================
#define BOARD_TARGET_NAME   "ESP32-S3"
#define PIN_I2C_SDA         8   // I2C SDA chuẩn trên ESP32-S3
#define PIN_I2C_SCL         9   // I2C SCL chuẩn trên ESP32-S3
#define PIN_RTC_SQW         6   // Xung SQW 1Hz ngắt từ DS3231
#define PIN_BAT_ADC         1   // ADC1_CH0 (ESP32-S3 không có GPIO 34)
#define PIN_RELAY           7   // Relay cảnh báo chuông/đèn
#define PIN_BTN_WAKE        4   // Nút WAKE / Chuyển trang OLED
#define PIN_BTN_ACK         5   // Nút ACK / Mute cảnh báo
#define PIN_BTN_TEST        15  // Nút TEST giả lập 9.5°C
#define PIN_STATUS_LED      2   // LED trạng thái hệ thống
#define PIN_WIFI_RESET_BTN  0   // Nút BOOT: nhấn ngắn ngắt/nối Wi-Fi, giữ 5s reset cấu hình Wi-Fi
#define PIN_SD_CS           10  // MicroSD qua FSPI (bus SPI riêng, không chung với Flash)
#define PIN_SD_MOSI         11
#define PIN_SD_SCK          12
#define PIN_SD_MISO         13
#else
// ============================================================================
// ESP32 Classic Pinout (ESP32-WROOM-32 / DevKit v1)
// ============================================================================
#define BOARD_TARGET_NAME   "ESP32-Classic"
#define PIN_I2C_SDA         21
#define PIN_I2C_SCL         22
#define PIN_RTC_SQW         27
#define PIN_BAT_ADC         34
#define PIN_RELAY           26
#define PIN_BTN_WAKE        32
#define PIN_BTN_ACK         33
#define PIN_BTN_TEST        25
#define PIN_STATUS_LED      2
#define PIN_WIFI_RESET_BTN  0
#define PIN_SD_CS           5   // MicroSD qua VSPI
#define PIN_SD_SCK          18
#define PIN_SD_MISO         19
#define PIN_SD_MOSI         23
#endif

#ifndef GSP_BATTERY_CONNECTED
#define GSP_BATTERY_CONNECTED 0
#endif

// Device & Network Identity
#define DEVICE_ID           "GSP-TRUCK-01"
#define DEFAULT_AP_CLIENT   "192.168.4.2"

constexpr uint16_t MQTT_PORT              = 1883;
constexpr uint16_t MQTT_KEEPALIVE_SEC     = 30;
constexpr uint16_t MQTT_BUFFER_SIZE       = 1024;
constexpr uint32_t MQTT_ACK_TIMEOUT_MS    = 3000;
constexpr uint8_t  MQTT_QOS_AT_LEAST_ONCE = 1;
constexpr uint16_t UDP_DISCOVERY_PORT     = 8888;
constexpr uint32_t WIFI_RESET_HOLD_MS     = 5000;
constexpr uint32_t WIFI_TOGGLE_PRESS_MAX_MS = 1000; // Nhấn BOOT ngắn hơn mức này: ngắt/nối Wi-Fi
constexpr uint32_t STATUS_TICK_MS         = 20;   // Chu kỳ quét nút BOOT và cập nhật LED
constexpr uint32_t MQTT_RECONNECT_MS      = 3000;
constexpr uint8_t  TELEMETRY_QUEUE_LEN    = 180;  // 30 phút khi mất mạng và rút thẻ; 264 byte RAM/bản ghi

// ============================================================================
// CHỌN LOẠI CẢM BIẾN NHIỆT ẨM
// ============================================================================
#if !defined(SENSOR_TYPE_SHT30) && !defined(SENSOR_TYPE_SHT40)
#define SENSOR_TYPE_SHT40   // <-- Mặc định là SHT40. Đổi thành SENSOR_TYPE_SHT30 nếu dùng SHT30
#endif

#if defined(SENSOR_TYPE_SHT40)
#define SENSOR_NAME                 "SHT40"
#define SENSOR_I2C_ADDR             0x44
#define SENSOR_CONVERSION_DELAY_MS  10      // SHT40 đo High-precision chỉ mất 8.2ms
#define SENSOR_CMD_BYTE_1           0xFD    // 0xFD: Lệnh đo High-precision của SHT40
#define SENSOR_CMD_LEN              1
#define SENSOR_DECODE_FUNC          gsp::decodeSht40
#else
#define SENSOR_NAME                 "SHT30"
#define SENSOR_I2C_ADDR             0x44
#define SENSOR_CONVERSION_DELAY_MS  20      // SHT30 đo mất ~15ms
#define SENSOR_CMD_BYTE_1           0x24    // 0x2400: Lệnh đo High-precision của SHT30
#define SENSOR_CMD_BYTE_2           0x00
#define SENSOR_CMD_LEN              2
#define SENSOR_DECODE_FUNC          gsp::decodeSht30
#endif

// I2C & Peripheral Timing
constexpr uint8_t  SHT30_ADDRESS          = SENSOR_I2C_ADDR;
constexpr uint8_t  DS3231_ADDRESS         = 0x68;
constexpr uint8_t  OLED_ADDRESS           = 0x3c;
constexpr uint32_t I2C_CLOCK_HZ           = 400000;
constexpr uint32_t SENSOR_INTERVAL_MS     = 2000;
constexpr uint32_t SAMPLE_INTERVAL_MS     = 10000;
constexpr uint32_t SENSOR_MAX_AGE_MS      = 5000;
constexpr uint32_t SENSOR_FAULT_HOLD_MS   = 5000;  // Lỗi liên tục từng này mới báo server mất cảm biến
constexpr uint32_t SENSOR_RECOVERY_HOLD_MS = 10000; // Đọc tốt liên tục từng này mới báo đã hồi phục
constexpr uint32_t BUTTON_DEBOUNCE_MS     = 35;
constexpr uint32_t GSP_TEST_DURATION_MS   = 15000;
constexpr uint32_t STATUS_LOG_INTERVAL_MS = 10000;

constexpr uint32_t SEQUENCE_INITIAL       = 1000;

// MicroSD offline buffer
constexpr uint32_t SD_SPI_HZ              = 4000000;
constexpr uint32_t SD_FIRST_REMOUNT_MS    = 1000;  // Thẻ đang chạy tốt mà lỗi: thử gắn lại sớm một lần
constexpr uint32_t SD_REMOUNT_MS          = 5000;  // Các lần sau; mỗi lần hỏng chặn tác vụ mạng khoảng 1 giây
constexpr uint32_t SD_OFFSET_RETRY_MS     = 15000; // Chờ trước khi ghi lại vị trí đồng bộ bị lỗi
constexpr uint8_t  SD_READ_ATTEMPTS       = 3;     // Số lần đọc lỗi liên tiếp trước khi ngắt thẻ
constexpr uint8_t  SD_MAX_READ_RETRIES    = 3;    // Số lần ngắt thẻ tại cùng một vị trí trước khi bỏ qua sector hỏng
constexpr uint32_t SD_SECTOR_BYTES        = 512;
constexpr uint8_t  SD_MAX_SKIP_SECTORS    = 64;   // Hỏng liên tiếp nhiều hơn mức này: coi như thẻ lỗi, không bỏ qua
constexpr uint8_t  SYNC_BATCH_RECORDS     = 10;   // Nhỏ để bản tin thời gian thực luôn được ưu tiên
