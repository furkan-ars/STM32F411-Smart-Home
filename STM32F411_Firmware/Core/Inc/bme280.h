#ifndef BME280_H
#define BME280_H

#include <stdbool.h>
#include <stdint.h>

void BME280_Service(uint32_t now_ms);
bool BME280_GetTemperature(int32_t *centi_celsius);
bool BME280_GetPressure(uint32_t *pascal);

#endif
