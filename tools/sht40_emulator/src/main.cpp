/*==========================================================================================
- ARDUINO NANO GIẢ LẬP CẢM BIẾN SHT40 (0x44) + LCD 16x2
 *==========================================================================================*/
#include <Arduino.h>
#include <Wire.h>
#include <LiquidCrystal.h>

// Khởi tạo LCD theo sơ đồ chân hiện tại
LiquidCrystal lcd(11, 9, 6, 5, 4, 3);

// Địa chỉ I2C của SHT40 (bản SHT40-AD1B), chân A4 = SDA, A5 = SCL
#define SHT40_I2C_ADDR      0x44

// Tập lệnh SHT40: mỗi lệnh chỉ dài 1 byte (SHT30 dùng lệnh 2 byte)
#define SHT40_CMD_MEASURE_HIGH    0xFD
#define SHT40_CMD_MEASURE_MEDIUM  0xF6
#define SHT40_CMD_MEASURE_LOW     0xE0
#define SHT40_CMD_READ_SERIAL     0x89
#define SHT40_CMD_SOFT_RESET      0x94
// Các lệnh bật heater rồi đo (200/110/20 mW, 1 s hoặc 0.1 s)
#define SHT40_CMD_HEAT_200MW_1S   0x39
#define SHT40_CMD_HEAT_200MW_01S  0x32
#define SHT40_CMD_HEAT_110MW_1S   0x2F
#define SHT40_CMD_HEAT_110MW_01S  0x24
#define SHT40_CMD_HEAT_20MW_1S    0x1E
#define SHT40_CMD_HEAT_20MW_01S   0x15

// Số serial giả, trả về cho lệnh 0x89
#define SHT40_SERIAL_HIGH   0x1234
#define SHT40_SERIAL_LOW    0x5678

#define SHT40_FRAME_LEN     6

// Chân Analog đọc biến trở 10K
#define PIN_TEMP_POT        A0
#define PIN_HUM_POT         A1

// ================= BIẾN TOÀN CỤC CHO SHT40 (0x44) =================
// Khung 6 byte: [T_MSB, T_LSB, T_CRC, RH_MSB, RH_LSB, RH_CRC]
volatile uint8_t g_sht40Frame[SHT40_FRAME_LEN];
volatile uint8_t g_lastCommand = SHT40_CMD_MEASURE_HIGH;

//==========================================================================================
// Tính toán CRC-8 và cập nhật gói 6 byte SHT40
//==========================================================================================
uint8_t calculateSHT40_CRC8(const uint8_t *data, uint8_t len) {
  uint8_t crc = 0xFF;
  for (uint8_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; bit++) {
      crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x31) : (uint8_t)(crc << 1);
    }
  }
  return crc;
}

// Ghép 2 giá trị 16 bit thành khung 6 byte, mỗi giá trị kèm 1 byte CRC
void buildSHT40Frame(uint16_t first, uint16_t second, uint8_t *frame) {
  frame[0] = (uint8_t)(first >> 8);
  frame[1] = (uint8_t)(first & 0xFF);
  frame[2] = calculateSHT40_CRC8(&frame[0], 2);
  frame[3] = (uint8_t)(second >> 8);
  frame[4] = (uint8_t)(second & 0xFF);
  frame[5] = calculateSHT40_CRC8(&frame[3], 2);
}

// Công thức datasheet SHT40:
//   T  = -45 + 175 * S_T  / 65535
//   RH =  -6 + 125 * S_RH / 65535   (SHT30 là 100 * S_RH / 65535)
void updateSHT40Payload(float tempC, float humPct) {
  tempC  = constrain(tempC, -40.0f, 125.0f);
  humPct = constrain(humPct, 0.0f, 100.0f);

  uint16_t rawTemp = (uint16_t)(((tempC + 45.0f) * 65535.0f) / 175.0f + 0.5f);
  uint16_t rawHum  = (uint16_t)(((humPct + 6.0f) * 65535.0f) / 125.0f + 0.5f);

  uint8_t frame[SHT40_FRAME_LEN];
  buildSHT40Frame(rawTemp, rawHum, frame);

  noInterrupts();
  for (uint8_t i = 0; i < SHT40_FRAME_LEN; i++) {
    g_sht40Frame[i] = frame[i];
  }
  interrupts();
}

//==========================================================================================
// Xử lý Ngắt I2C cho SHT40 (0x44)
//==========================================================================================
void onI2CReceive(int numBytes) {
  if (numBytes >= 1) {
    g_lastCommand = Wire.read();
  }
  // Xóa bộ đệm nếu còn byte thừa
  while (Wire.available()) {
    Wire.read();
  }
}

void sendMeasurement() {
  uint8_t txBuf[SHT40_FRAME_LEN];
  for (uint8_t i = 0; i < SHT40_FRAME_LEN; i++) {
    txBuf[i] = g_sht40Frame[i];
  }
  Wire.write(txBuf, SHT40_FRAME_LEN);
}

void sendSerialNumber() {
  uint8_t txBuf[SHT40_FRAME_LEN];
  buildSHT40Frame(SHT40_SERIAL_HIGH, SHT40_SERIAL_LOW, txBuf);
  Wire.write(txBuf, SHT40_FRAME_LEN);
}

void onI2CRequest() {
  switch (g_lastCommand) {
    case SHT40_CMD_MEASURE_HIGH:
    case SHT40_CMD_MEASURE_MEDIUM:
    case SHT40_CMD_MEASURE_LOW:
    case SHT40_CMD_HEAT_200MW_1S:
    case SHT40_CMD_HEAT_200MW_01S:
    case SHT40_CMD_HEAT_110MW_1S:
    case SHT40_CMD_HEAT_110MW_01S:
    case SHT40_CMD_HEAT_20MW_1S:
    case SHT40_CMD_HEAT_20MW_01S:
      sendMeasurement();
      break;

    case SHT40_CMD_READ_SERIAL:
      sendSerialNumber();
      break;

    case SHT40_CMD_SOFT_RESET:
    default:
      // Không có dữ liệu để trả: Master sẽ nhận byte rác và báo lỗi CRC,
      // tránh việc driver SHT30 đọc nhầm ra độ ẩm sai mà không biết.
      break;
  }
}

//==========================================================================================
// Hiển thị LCD 16x2
//==========================================================================================
void updateLCDDisplay(float tempC, float humPct) {
  char tBuf[6], hBuf[6];
  char line0[17], line1[17];

  dtostrf(tempC, 5, 1, tBuf);
  dtostrf(humPct, 5, 1, hBuf);
  
  // Dòng 1 hiển thị Nhiệt độ, Dòng 2 hiển thị Độ ẩm cho rõ ràng
  snprintf(line0, sizeof(line0), "Temp: %s \xDF" "C  ", tBuf);
  snprintf(line1, sizeof(line1), "Humi: %s %%   ", hBuf);

  lcd.setCursor(0, 0);
  lcd.print(line0);
  lcd.setCursor(0, 1);
  lcd.print(line1);
}

void setup() {
  lcd.begin(16, 2);
  lcd.clear();

  // Có sẵn khung dữ liệu hợp lệ trước khi Master kịp hỏi
  updateSHT40Payload(5.0f, 50.0f);

  // Khởi tạo I2C Slave đơn ở địa chỉ SHT40 (0x44)
  Wire.begin(SHT40_I2C_ADDR);
  digitalWrite(SDA, LOW); // Tắt pull-up 5V nội để an toàn cho mạch 3.3V (ESP32)
  digitalWrite(SCL, LOW);
  Wire.onReceive(onI2CReceive);
  Wire.onRequest(onI2CRequest);
}

void loop() {
  // Đọc biến trở A0 (lấy trung bình 16 lần để chống nhiễu)
  long adcSum = 0;
  for (uint8_t i = 0; i < 16; i++) {
    adcSum += analogRead(PIN_TEMP_POT);
  }
  float adcAvg = adcSum / 16.0f;

  // Quy đổi ra nhiệt độ (-5.0°C đến 15.0°C) và độ ẩm (20.0% đến 80.0%)
  float tempC = roundf((-5.0f + (adcAvg / 1023.0f) * 20.0f) * 10.0f) / 10.0f;
  float humPct = roundf((20.0f + (adcAvg / 1023.0f) * 60.0f) * 10.0f) / 10.0f;

  updateSHT40Payload(tempC, humPct);
  updateLCDDisplay(tempC, humPct);

  delay(100);
}