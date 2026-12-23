#include "app.h"
#include "bme280.h"
#include "main.h"
#include "usb_device.h"
#include "usbd_cdc_if.h"

#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern ADC_HandleTypeDef hadc1;
extern TIM_HandleTypeDef htim1;
extern TIM_HandleTypeDef htim4;
extern TIM_HandleTypeDef htim5;
extern USBD_HandleTypeDef hUsbDeviceFS;

#define LIGHT_LOW         1400U
#define LIGHT_HIGH        3800U
#define MANUAL_TIMEOUT    2000U
#define USB_TX_TIMEOUT     200U
#define SENSOR_STARTUP_MS  500U
#define BUTTON_SAMPLES       4U
#define CLIMATE_LIMIT_CENTI_C 3000

static volatile uint32_t clock_ms;
static volatile uint16_t adc_value;
static volatile bool adc_valid;
static volatile bool manual_edge;

static bool stopped = true;
static bool check_sensor_faults;
static bool automatic = true;
static uint16_t target_angle = 90U;
static uint32_t last_master_ms;
static uint32_t last_sample_ms;
//static uint8_t manual_count;
static uint8_t auto_count;

static volatile uint8_t rx_head;
static volatile uint8_t rx_tail;
static volatile bool rx_overflow;
static volatile uint8_t rx_ring[256];

static char request[48];
static size_t request_length;
static bool skip_line;

static char replies[2][96];
static uint8_t reply_slot;
static uint16_t reply_length;
static uint32_t reply_started;

static uint32_t irq_lock(void)
{
    uint32_t previous = __get_PRIMASK();
    __disable_irq();
    return previous;
}

static void set_servo_output(void)
{
    /* TIM4 counts microseconds. 0..180 degrees maps to 1000..2000 us. */
    uint32_t pulse = stopped ? 0U : 1000U + (1000U * target_angle) / 180U;
    __HAL_TIM_SET_COMPARE(&htim4, TIM_CHANNEL_3, pulse);
}

void App_Init(void)
{
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_1, 0U);
    set_servo_output();
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14 | GPIO_PIN_15, GPIO_PIN_RESET);

    if (HAL_TIM_PWM_Start(&htim4, TIM_CHANNEL_3) != HAL_OK ||
        HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_1) != HAL_OK ||
        HAL_TIM_Base_Start_IT(&htim5) != HAL_OK) {
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_15, GPIO_PIN_SET);
        Error_Handler();
    }
}

void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *timer)
{
    if (timer->Instance == TIM5) {
        clock_ms += 10U;
    }
}

void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *adc)
{
    if (adc->Instance == ADC1) {
        adc_value = (uint16_t)HAL_ADC_GetValue(adc);
        adc_valid = true;
    }
}

void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *adc)
{
    if (adc->Instance == ADC1) {
        adc_valid = false;
    }
}

void HAL_GPIO_EXTI_Callback(uint16_t pin)
{
    if (pin == GPIO_PIN_12) {
        manual_edge = true;
    }
}

void App_UsbRx(const uint8_t *bytes, uint32_t length)
{
    for (uint32_t i = 0; i < length; ++i) {
        uint8_t next = (uint8_t)(rx_head + 1U);

        if (next == rx_tail) {
            rx_overflow = true;
            return;
        }

        rx_ring[rx_head] = bytes[i];
        rx_head = next;
    }
}

static void control_step(uint32_t now)
{
    if (now == last_sample_ms) {
        return;
    }

    last_sample_ms = now;
    (void)HAL_ADC_Start_IT(&hadc1);

    /* PB12: STOP kilitlenir; USB ve olcumler devam eder. */
    uint32_t previous = irq_lock();
    bool stop_edge = manual_edge;
    manual_edge = false;
    __set_PRIMASK(previous);

    bool stop_down = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_12) == GPIO_PIN_RESET;
    bool mod_down = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_13) == GPIO_PIN_RESET;
    bool stop_now = stop_edge || stop_down;

    if (stop_now) {
        stopped = true;
    }

    /* PB13: STOP sonrasi yeni bir basista otomatik modu baslat. */
    if (!mod_down) {
        auto_count = 0U;
    } else if (stop_now) {
        auto_count = BUTTON_SAMPLES;
    } else if (auto_count < BUTTON_SAMPLES) {
        if (++auto_count == BUTTON_SAMPLES) {
            automatic = true;
            stopped = false;
        }
    }

    if (!automatic && now - last_master_ms >= MANUAL_TIMEOUT) {
        automatic = true;
    }

    if (!stopped && automatic && adc_valid) {
        uint16_t reading = adc_value;

        if (reading <= LIGHT_LOW) {
            target_angle = 30U;
        } else if (reading >= LIGHT_HIGH) {
            target_angle = 150U;
        } else {
            uint32_t span = LIGHT_HIGH - LIGHT_LOW;
            uint32_t offset = reading - LIGHT_LOW;
            target_angle = (uint16_t)(30U + (120U * offset + span / 2U) / span);
        }
    }

    set_servo_output();

    if (now >= SENSOR_STARTUP_MS) {
        check_sensor_faults = true;
    }

    int32_t temperature = 0;
    const bool temperature_ok = BME280_GetTemperature(&temperature);

    /* PA8: gecerli sicaklik <= 30.00 C ise %50 PWM, aksi halde %0. */
    const uint32_t pa8_period = __HAL_TIM_GET_AUTORELOAD(&htim1) + 1U;
    const uint32_t pa8_pulse = (temperature_ok && temperature <= CLIMATE_LIMIT_CENTI_C)
                               ? (pa8_period / 2U) : 0U;
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_1, pa8_pulse);

    bool sensors_ok = adc_valid && temperature_ok;
    bool fault = check_sensor_faults && !sensors_ok;

    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14,
                      sensors_ok ? GPIO_PIN_SET : GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_15,
                      fault ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

static bool decimal_token(const char *token, size_t max_length)
{
    return token && *token && strlen(token) <= max_length &&
            token[strspn(token, "0123456789")] == '\0';
}

static int pa8_pwm_percent(void)
{
    if (htim1.Instance != TIM1) {
        return -1;
    }

    if ((TIM1->CR1 & TIM_CR1_CEN) == 0U ||
        (TIM1->CCER & TIM_CCER_CC1E) == 0U ||
        (TIM1->BDTR & TIM_BDTR_MOE) == 0U) {
        return 0;
    }

    const uint32_t period = __HAL_TIM_GET_AUTORELOAD(&htim1) + 1U;
    const uint32_t pulse = __HAL_TIM_GET_COMPARE(&htim1, TIM_CHANNEL_1);

    if (pulse >= period) {
        return 100;
    }

    return (int)((pulse * 100U + period / 2U) / period);
}

static void process_request(uint32_t now)
{
    char *id = strtok(request, " ");
    char *command = strtok(NULL, " ");
    char *argument = strtok(NULL, " ");
    char *extra = strtok(NULL, " ");

    if (!decimal_token(id, 9U)) {
        return;
    }

    const char *status = "BAD_CMD";

    if (command && !extra) {
        if (strcmp(command, "GET") == 0 && !argument) {
            last_master_ms = now;
            status = "OK";
        } else if (strcmp(command, "AUTO") == 0 && !argument) {
            automatic = true;
            status = "OK";
        } else if (strcmp(command, "SET") == 0 &&
                   decimal_token(argument, 3U)) {
            unsigned long value = strtoul(argument, NULL, 10);

            if (value > 180U) {
                status = "RANGE";
            } else if (stopped) {
                status = "STOP";
            } else {
                target_angle = (uint16_t)value;
                automatic = false;
                last_master_ms = now;
                set_servo_output();
                status = "OK";
            }
        }
    }

    int32_t centi;
    char temp[16] = "NA";
    char light[8] = "NA";
    char pressure[12] = "NA";
    uint32_t pascal;

    if (BME280_GetTemperature(&centi)) {
        snprintf(temp, sizeof temp, "%ld", (long)centi);
    }

    if (adc_valid) {
        snprintf(light, sizeof light, "%u", (unsigned)adc_value);
    }

    if (BME280_GetPressure(&pascal)) {
        snprintf(pressure, sizeof pressure, "%lu", (unsigned long)pascal);
    }
    unsigned green = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_14) == GPIO_PIN_SET;
    unsigned red = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_15) == GPIO_PIN_SET;

    int count = snprintf(replies[reply_slot], sizeof replies[0],
                         "%s %s %s %s %u %u %u %u %u %d %s\n",
                         id, status, temp, light, (unsigned)target_angle,
                         (unsigned)automatic, (unsigned)stopped,
                         green, red, pa8_pwm_percent(), pressure);

    if (count > 0 && (size_t)count < sizeof replies[0]) {
        reply_length = (uint16_t)count;
        reply_started = now;
    }
}

static void service_usb(uint32_t now)
{
    if (reply_length) {
        uint8_t status = USBD_BUSY;
        uint32_t previous = irq_lock();

        if (hUsbDeviceFS.dev_state == USBD_STATE_CONFIGURED) {
            status = CDC_Transmit_FS((uint8_t *)replies[reply_slot],
                                     reply_length);
        }

        __set_PRIMASK(previous);

        if (status == USBD_OK) {
            /* Keep the submitted buffer intact until the USB transfer ends. */
            reply_slot ^= 1U;
            reply_length = 0U;
        } else if (now - reply_started >= USB_TX_TIMEOUT) {
            reply_length = 0U;
        }
        return;
    }

    uint32_t previous = irq_lock();

    if (rx_overflow) {
        rx_tail = rx_head;
        rx_overflow = false;
        skip_line = true;
        request_length = 0U;
    }

    __set_PRIMASK(previous);

    for (unsigned i = 0; i < 32U && rx_tail != rx_head; ++i) {
        char byte = (char)rx_ring[rx_tail];
        rx_tail = (uint8_t)(rx_tail + 1U);

        if (byte == '\n') {
            if (!skip_line && request_length) {
                request[request_length] = '\0';
                process_request(now);
            }

            request_length = 0U;
            skip_line = false;

            if (reply_length) {
                return;
            }
        } else if (byte != '\r' && !skip_line) {
            if (request_length < sizeof request - 1U &&
                byte >= ' ' && byte <= '~') {
                request[request_length++] = byte;
            } else {
                skip_line = true;
            }
        }
    }
}

void App_Run(void)
{
    uint32_t now = clock_ms;

    control_step(now);
    BME280_Service(now);
    service_usb(now);
}
