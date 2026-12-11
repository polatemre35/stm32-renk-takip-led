/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file    main.h
  * @brief   Renk Takip -> LED Parlaklık + Sıcaklık Telemetrisi (NUCLEO-G491RE)
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __MAIN_H
#define __MAIN_H

#ifdef __cplusplus
extern "C" {
#endif

#include "stm32g4xx_hal.h"

void HAL_TIM_MspPostInit(TIM_HandleTypeDef *htim);
void Error_Handler(void);

#define B1_Pin               GPIO_PIN_13
#define B1_GPIO_Port         GPIOC
#define LPUART1_TX_Pin       GPIO_PIN_2
#define LPUART1_TX_GPIO_Port GPIOA
#define LPUART1_RX_Pin       GPIO_PIN_3
#define LPUART1_RX_GPIO_Port GPIOA
#define LD2_PWM_Pin          GPIO_PIN_5      /* LD2 LED, TIM2_CH1 (AF1) */
#define LD2_PWM_GPIO_Port    GPIOA

#ifdef __cplusplus
}
#endif

#endif /* __MAIN_H */
