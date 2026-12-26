#pragma once
#include <stddef.h>
#include <stdint.h>
#define pdPASS 1
int xTaskCreate(void (*task)(void *), const char *name, unsigned stack,
                void *arg, unsigned priority, void *handle);
void vTaskDelay(unsigned ticks);
