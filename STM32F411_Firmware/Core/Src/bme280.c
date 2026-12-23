#include "bme280.h"
#include "main.h"

extern I2C_HandleTypeDef hi2c1;

#define BME280_ADDRESS  (0x76U << 1)
#define REG_ID          0xD0U
#define REG_STATUS      0xF3U
#define REG_CALIB       0x88U
#define REG_CONTROL     0xF4U
#define REG_MEASURE        0xF7U

typedef enum {
    READ_ID,
    READ_STATUS,
    READ_CALIBRATION,
    WRITE_CONTROL,
    READ_MEASUREMENTS
} SensorStep;

typedef enum {
    WAITING,
    COMPLETE,
    FAILED
} TransferResult;

static SensorStep step = READ_ID;
static volatile TransferResult transfer_result;

static bool transfer_active;
static bool temperature_valid;
static bool pressure_valid;
static uint32_t transfer_started;
static uint32_t next_sample = 30U;

static uint8_t data[24];
static uint8_t control = 0x27U;  /* Temperature x1, pressure x1, normal mode. */
static uint16_t dig_t1;
static int16_t dig_t2;
static int16_t dig_t3;
static int32_t temperature;
static uint32_t pressure_pa;

static struct {
    uint16_t p1;
    int16_t p2;
    int16_t p3;
    int16_t p4;
    int16_t p5;
    int16_t p6;
    int16_t p7;
    int16_t p8;
    int16_t p9;
} cal;

static uint16_t read_le16(const uint8_t *bytes)
{
    return (uint16_t)bytes[0] | ((uint16_t)bytes[1] << 8);
}

static HAL_StatusTypeDef read_registers(uint8_t reg, uint16_t length)
{
    return HAL_I2C_Mem_Read_IT(&hi2c1, BME280_ADDRESS, reg,
                               I2C_MEMADD_SIZE_8BIT, data, length);
}

static int32_t read_raw20(const uint8_t *bytes)
{
    return ((int32_t)bytes[0] << 12) | ((int32_t)bytes[1] << 4) |
           (bytes[2] >> 4);
}

static bool compensate_pressure(int32_t raw, int32_t fine)
{
    if (raw == 0x80000 || cal.p1 == 0U || cal.p1 == 0xFFFFU) {
        return false;
    }

    /* Bosch BME280 pressure compensation; intermediate output is Pa x 256. */
    int64_t d = (int64_t)fine - 128000;
    int64_t d2 = d * d;
    int64_t offset = d2 * cal.p6 + d * cal.p5 * 131072LL
                   + (int64_t)cal.p4 * 34359738368LL;
    int64_t gain = (((1LL << 47) + ((d2 * cal.p3) >> 8)
                    + d * cal.p2 * 4096LL) * cal.p1) >> 33;
    if (gain == 0) {
        return false;
    }

    int64_t scaled = (((1048576LL - raw) * 2147483648LL - offset) * 3125) / gain;
    int64_t coarse = scaled >> 13;
    int64_t correction = (cal.p9 * coarse * coarse) >> 25;
    correction += ((int64_t)cal.p8 * scaled) >> 19;
    int64_t q8 = ((scaled + correction) >> 8) + (int64_t)cal.p7 * 16;
    if (q8 <= 0 || q8 > (int64_t)UINT32_MAX * 256) {
        return false;
    }

    pressure_pa = (uint32_t)((q8 + 128) / 256);
    return true;
}

static void update_measurements(void)
{
    int32_t raw = read_raw20(&data[3]);
    pressure_valid = false;
    temperature_valid = raw != 0x80000 &&
                        dig_t1 != 0U && dig_t1 != 0xFFFFU;
    if (!temperature_valid) {
        return;
    }

    int64_t v1 = (((raw >> 3) - 2L * dig_t1) * (int64_t)dig_t2) >> 11;
    int64_t delta = (raw >> 4) - (int32_t)dig_t1;
    int64_t v2 = (((delta * delta) >> 12) * dig_t3) >> 14;
    int32_t fine = (int32_t)(v1 + v2);
    temperature = (int32_t)(((int64_t)fine * 5 + 128) >> 8);
    pressure_valid = compensate_pressure(read_raw20(&data[0]), fine);
}

static void retry_initialization(uint32_t now)
{
    temperature_valid = false;
    pressure_valid = false;
    step = READ_ID;
    next_sample = now + 100U;
}

void HAL_I2C_MemRxCpltCallback(I2C_HandleTypeDef *i2c)
{
    if (i2c == &hi2c1) {
        transfer_result = COMPLETE;
    }
}

void HAL_I2C_MemTxCpltCallback(I2C_HandleTypeDef *i2c)
{
    if (i2c == &hi2c1) {
        transfer_result = COMPLETE;
    }
}

void HAL_I2C_ErrorCallback(I2C_HandleTypeDef *i2c)
{
    if (i2c == &hi2c1) {
        transfer_result = FAILED;
    }
}

void BME280_Service(uint32_t now)
{
    if (transfer_active) {
        TransferResult result = transfer_result;

        if (result == WAITING) {
            if (now - transfer_started >= 50U) {
                temperature_valid = false;
                pressure_valid = false;
            }
            return;
        }

        transfer_active = false;
        if (result == FAILED || (step == READ_ID && data[0] != 0x60U)) {
            retry_initialization(now);
            return;
        }

        switch (step) {
        case READ_ID:
            step = READ_STATUS;
            break;

        case READ_STATUS:
            if (data[0] & 0x01U) {
                next_sample = now + 10U;
            } else {
                step = READ_CALIBRATION;
            }
            break;

        case READ_CALIBRATION:
            dig_t1 = read_le16(&data[0]);
            dig_t2 = (int16_t)read_le16(&data[2]);
            dig_t3 = (int16_t)read_le16(&data[4]);
            cal.p1 = read_le16(&data[6]);
            cal.p2 = (int16_t)read_le16(&data[8]);
            cal.p3 = (int16_t)read_le16(&data[10]);
            cal.p4 = (int16_t)read_le16(&data[12]);
            cal.p5 = (int16_t)read_le16(&data[14]);
            cal.p6 = (int16_t)read_le16(&data[16]);
            cal.p7 = (int16_t)read_le16(&data[18]);
            cal.p8 = (int16_t)read_le16(&data[20]);
            cal.p9 = (int16_t)read_le16(&data[22]);
            step = WRITE_CONTROL;
            break;

        case WRITE_CONTROL:
            step = READ_MEASUREMENTS;
            next_sample = now + 30U;
            break;

        case READ_MEASUREMENTS:
            update_measurements();
            next_sample = now + 200U;
            break;
        }
    }

    if ((int32_t)(now - next_sample) < 0) {
        return;
    }

    HAL_StatusTypeDef status = HAL_ERROR;
    transfer_result = WAITING;

    switch (step) {
    case READ_ID:
        status = read_registers(REG_ID, 1U);
        break;
    case READ_STATUS:
        status = read_registers(REG_STATUS, 1U);
        break;
    case READ_CALIBRATION:
        status = read_registers(REG_CALIB, sizeof data);
        break;
    case WRITE_CONTROL:
        status = HAL_I2C_Mem_Write_IT(&hi2c1, BME280_ADDRESS, REG_CONTROL,
                                      I2C_MEMADD_SIZE_8BIT, &control, 1U);
        break;
    case READ_MEASUREMENTS:
        status = read_registers(REG_MEASURE, 6U);
        break;
    }

    if (status == HAL_OK) {
        transfer_started = now;
        transfer_active = true;
    } else {
        retry_initialization(now);
    }
}

bool BME280_GetTemperature(int32_t *centi_celsius)
{
    if (!temperature_valid) {
        return false;
    }

    *centi_celsius = temperature;
    return true;
}

bool BME280_GetPressure(uint32_t *pascal)
{
    if (!pressure_valid) {
        return false;
    }
    *pascal = pressure_pa;
    return true;
}
