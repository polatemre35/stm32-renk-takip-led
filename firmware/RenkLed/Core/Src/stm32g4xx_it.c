/* USER CODE BEGIN Header */
/**
  * @file    stm32g4xx_it.c
  * @brief   Kesme servis rutinleri
  */
/* USER CODE END Header */
#include "main.h"
#include "stm32g4xx_it.h"

extern UART_HandleTypeDef hlpuart1;

void NMI_Handler(void)        { while (1) {} }
void HardFault_Handler(void)  { while (1) {} }
void MemManage_Handler(void)  { while (1) {} }
void BusFault_Handler(void)   { while (1) {} }
void UsageFault_Handler(void) { while (1) {} }
void SVC_Handler(void)        {}
void DebugMon_Handler(void)   {}
void PendSV_Handler(void)     {}

/* 1 ms'lik sistem zamanlayıcısı -> HAL_GetTick() */
void SysTick_Handler(void)
{
  HAL_IncTick();
}

/* LPUART1 (ST-LINK sanal COM portu) kesmesi: bilgisayardan gelen her bayt */
void LPUART1_IRQHandler(void)
{
  HAL_UART_IRQHandler(&hlpuart1);
}
