/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Renk Takip -> LED Parlaklık + Sıcaklık Telemetrisi
  *                   NUCLEO-G491RE, STM32CubeIDE + HAL
  ******************************************************************************
  *  - LD2 (PA5) TIM2_CH1 PWM ile sürülür (1 kHz): parlaklık %0..100
  *  - ADC1 ile çipin DAHİLİ sıcaklık sensörü ve VREFINT okunur
  *    (VREFINT'ten gerçek besleme voltajı VDDA hesaplanır)
  *  - B1 mavi USER butonu (PC13) basma sayısı bilgisayara gönderilir
  *  - LPUART1 (ST-LINK sanal COM portu) 115200 8N1
  *
  *  Gelen:  "P<0-100>"     parlaklık ayarla       "R"   sayaç sıfırla
  *  Giden:  "S,<C>,<mV>"   her 1 sn (ör. S,33.4,3298)
  *          "B,<n>"        butona n. kez basıldı
  *          "HELLO,G491"   açılış
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* USER CODE END Includes */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define TELEMETRI_PERIYOT_MS  1000U
#define DEBOUNCE_MS           40U
#define PWM_PERIYOT           999U      /* TIM2 ARR: 1 MHz / 1000 = 1 kHz */
#define ORNEK_SAYISI          8U        /* ADC ortalama örnek sayısı */
#define RX_TAMPON_BOYUT       64U
/* USER CODE END PD */

/* Private variables ---------------------------------------------------------*/
ADC_HandleTypeDef hadc1;
UART_HandleTypeDef hlpuart1;
TIM_HandleTypeDef htim2;

/* USER CODE BEGIN PV */
static volatile uint8_t rxTampon[RX_TAMPON_BOYUT];
static volatile uint16_t rxYaz = 0;
static uint16_t rxOku = 0;
static uint8_t rxBayt;

static char satir[16];
static uint8_t satirUzunluk = 0;

static uint32_t butonSayaci = 0;
static uint32_t sonTelemetri = 0;
static GPIO_PinState butonIdle, butonOnceki;
static uint32_t butonZaman = 0;
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_ADC1_Init(void);
static void MX_LPUART1_UART_Init(void);
static void MX_TIM2_Init(void);
/* USER CODE BEGIN PFP */
static void Yaz(const char *s);
static uint32_t AdcOku(uint32_t kanal);
static uint32_t VddaOku_mV(void);
static int32_t SicaklikOku_x10(uint32_t vdda_mV);
static void ParlaklikAyarla(int yuzde);
static void SatirIsle(const char *s);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

static void Yaz(const char *s)
{
  HAL_UART_Transmit(&hlpuart1, (const uint8_t *)s, (uint16_t)strlen(s), 100);
}

/* Seçilen dahili kanalı ORNEK_SAYISI kez okuyup ortalamasını döndürür */
static uint32_t AdcOku(uint32_t kanal)
{
  ADC_ChannelConfTypeDef sConfig = {0};
  uint32_t toplam = 0;

  sConfig.Channel = kanal;
  sConfig.Rank = ADC_REGULAR_RANK_1;
  sConfig.SamplingTime = ADC_SAMPLETIME_640CYCLES_5;   /* sensör için >= 5 us */
  sConfig.SingleDiff = ADC_SINGLE_ENDED;
  sConfig.OffsetNumber = ADC_OFFSET_NONE;
  sConfig.Offset = 0;
  if (HAL_ADC_ConfigChannel(&hadc1, &sConfig) != HAL_OK)
  {
    Error_Handler();
  }

  for (uint32_t i = 0; i < ORNEK_SAYISI; i++)
  {
    HAL_ADC_Start(&hadc1);
    if (HAL_ADC_PollForConversion(&hadc1, 10) == HAL_OK)
    {
      toplam += HAL_ADC_GetValue(&hadc1);
    }
    HAL_ADC_Stop(&hadc1);
  }
  return toplam / ORNEK_SAYISI;
}

/* VREFINT fabrika kalibrasyonu ile gerçek besleme voltajı (mV) */
static uint32_t VddaOku_mV(void)
{
  uint32_t vref = AdcOku(ADC_CHANNEL_VREFINT);
  if (vref == 0U)
  {
    return 3300U;
  }
  return __LL_ADC_CALC_VREFANALOG_VOLTAGE(vref, LL_ADC_RESOLUTION_12B);
}

/* Dahili sıcaklık sensörü, fabrika kalibrasyon noktaları (TS_CAL1 / TS_CAL2)
 * kullanılarak 0.1 °C çözünürlükte hesaplanır. Dönen değer: °C x 10 */
static int32_t SicaklikOku_x10(uint32_t vdda_mV)
{
  int32_t ham = (int32_t)AdcOku(ADC_CHANNEL_TEMPSENSOR_ADC1);
  int32_t cal1 = (int32_t)(*TEMPSENSOR_CAL1_ADDR);
  int32_t cal2 = (int32_t)(*TEMPSENSOR_CAL2_ADDR);

  /* ölçümü kalibrasyondaki referans voltajına (3.0 V) ölçekle */
  int32_t olcekli = (ham * (int32_t)vdda_mV) / (int32_t)TEMPSENSOR_CAL_VREFANALOG;

  return ((olcekli - cal1) * (TEMPSENSOR_CAL2_TEMP - TEMPSENSOR_CAL1_TEMP) * 10) / (cal2 - cal1)
         + (TEMPSENSOR_CAL1_TEMP * 10);
}

/* %0..100 -> PWM. Göz logaritmik algıladığı için karesel eğri kullanılır */
static void ParlaklikAyarla(int yuzde)
{
  if (yuzde < 0)   { yuzde = 0; }
  if (yuzde > 100) { yuzde = 100; }
  uint32_t karsilastirma = ((uint32_t)yuzde * (uint32_t)yuzde * (PWM_PERIYOT + 1U)) / 10000U;
  __HAL_TIM_SET_COMPARE(&htim2, TIM_CHANNEL_1, karsilastirma);
}

static void SatirIsle(const char *s)
{
  if (s[0] == 'P' || s[0] == 'p')
  {
    ParlaklikAyarla(atoi(s + 1));
  }
  else if (s[0] == 'R' || s[0] == 'r')
  {
    butonSayaci = 0;
    Yaz("B,0\r\n");
  }
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == LPUART1)
  {
    uint16_t sonraki = (uint16_t)((rxYaz + 1U) % RX_TAMPON_BOYUT);
    if (sonraki != rxOku)
    {
      rxTampon[rxYaz] = rxBayt;
      rxYaz = sonraki;
    }
    HAL_UART_Receive_IT(&hlpuart1, &rxBayt, 1);
  }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == LPUART1)
  {
    HAL_UART_Receive_IT(&hlpuart1, &rxBayt, 1);
  }
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  */
int main(void)
{
  /* USER CODE BEGIN 1 */
  char mesaj[40];
  /* USER CODE END 1 */

  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  MX_GPIO_Init();
  MX_ADC1_Init();
  MX_LPUART1_UART_Init();
  MX_TIM2_Init();

  /* USER CODE BEGIN 2 */
  /* ADC kalibrasyonu (fabrika ayarlarıyla daha doğru ölçüm) */
  HAL_ADCEx_Calibration_Start(&hadc1, ADC_SINGLE_ENDED);

  HAL_TIM_PWM_Start(&htim2, TIM_CHANNEL_1);

  butonIdle = HAL_GPIO_ReadPin(B1_GPIO_Port, B1_Pin);
  butonOnceki = butonIdle;

  /* Açılış animasyonu: LED yavaşça yanıp söner */
  for (int i = 0; i <= 100; i += 5)  { ParlaklikAyarla(i); HAL_Delay(10); }
  for (int i = 100; i >= 0; i -= 5)  { ParlaklikAyarla(i); HAL_Delay(10); }

  HAL_UART_Receive_IT(&hlpuart1, &rxBayt, 1);
  Yaz("HELLO,G491\r\n");
  /* USER CODE END 2 */

  /* USER CODE BEGIN WHILE */
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    /* 1) Bilgisayardan gelen komutlar */
    while (rxOku != rxYaz)
    {
      char c = (char)rxTampon[rxOku];
      rxOku = (uint16_t)((rxOku + 1U) % RX_TAMPON_BOYUT);
      if (c == '\n' || c == '\r')
      {
        if (satirUzunluk > 0U)
        {
          satir[satirUzunluk] = '\0';
          SatirIsle(satir);
          satirUzunluk = 0;
        }
      }
      else if (c >= ' ' && c <= '~' && satirUzunluk < sizeof(satir) - 1U)
      {
        /* sadece yazdırılabilir karakterler kabul edilir */
        satir[satirUzunluk++] = c;
      }
    }

    /* 2) Buton: basma anında bir kez sayılır */
    GPIO_PinState b = HAL_GPIO_ReadPin(B1_GPIO_Port, B1_Pin);
    if (b != butonOnceki && (HAL_GetTick() - butonZaman) > DEBOUNCE_MS)
    {
      butonZaman = HAL_GetTick();
      butonOnceki = b;
      if (b != butonIdle)
      {
        butonSayaci++;
        snprintf(mesaj, sizeof(mesaj), "B,%lu\r\n", (unsigned long)butonSayaci);
        Yaz(mesaj);
      }
    }

    /* 3) Her saniye sıcaklık + VDDA */
    if ((HAL_GetTick() - sonTelemetri) >= TELEMETRI_PERIYOT_MS)
    {
      sonTelemetri = HAL_GetTick();
      uint32_t vdda = VddaOku_mV();
      int32_t t10 = SicaklikOku_x10(vdda);
      const char *isaret = (t10 < 0) ? "-" : "";
      int32_t mutlak = (t10 < 0) ? -t10 : t10;
      snprintf(mesaj, sizeof(mesaj), "S,%s%ld.%ld,%lu\r\n", isaret,
               (long)(mutlak / 10), (long)(mutlak % 10), (unsigned long)vdda);
      Yaz(mesaj);
    }
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration: HSI 16 MHz -> PLL -> 170 MHz
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  HAL_PWREx_ControlVoltageScaling(PWR_REGULATOR_VOLTAGE_SCALE1_BOOST);

  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSI;
  RCC_OscInitStruct.HSIState = RCC_HSI_ON;
  RCC_OscInitStruct.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSI;
  RCC_OscInitStruct.PLL.PLLM = RCC_PLLM_DIV4;
  RCC_OscInitStruct.PLL.PLLN = 85;
  RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV2;
  RCC_OscInitStruct.PLL.PLLQ = RCC_PLLQ_DIV2;
  RCC_OscInitStruct.PLL.PLLR = RCC_PLLR_DIV2;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK
                              | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV1;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;
  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_4) != HAL_OK)
  {
    Error_Handler();
  }
}

/**
  * @brief ADC1: 12 bit, tek dönüşüm, yazılım tetiklemeli, kanal her okumada seçilir
  */
static void MX_ADC1_Init(void)
{
  ADC_MultiModeTypeDef multimode = {0};

  hadc1.Instance = ADC1;
  hadc1.Init.ClockPrescaler = ADC_CLOCK_SYNC_PCLK_DIV4;
  hadc1.Init.Resolution = ADC_RESOLUTION_12B;
  hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;
  hadc1.Init.GainCompensation = 0;
  hadc1.Init.ScanConvMode = ADC_SCAN_DISABLE;
  hadc1.Init.EOCSelection = ADC_EOC_SINGLE_CONV;
  hadc1.Init.LowPowerAutoWait = DISABLE;
  hadc1.Init.ContinuousConvMode = DISABLE;
  hadc1.Init.NbrOfConversion = 1;
  hadc1.Init.DiscontinuousConvMode = DISABLE;
  hadc1.Init.ExternalTrigConv = ADC_SOFTWARE_START;
  hadc1.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_NONE;
  hadc1.Init.DMAContinuousRequests = DISABLE;
  hadc1.Init.Overrun = ADC_OVR_DATA_OVERWRITTEN;
  hadc1.Init.OversamplingMode = DISABLE;
  if (HAL_ADC_Init(&hadc1) != HAL_OK)
  {
    Error_Handler();
  }

  multimode.Mode = ADC_MODE_INDEPENDENT;
  if (HAL_ADCEx_MultiModeConfigChannel(&hadc1, &multimode) != HAL_OK)
  {
    Error_Handler();
  }
}

/**
  * @brief LPUART1: 115200 8N1
  */
static void MX_LPUART1_UART_Init(void)
{
  hlpuart1.Instance = LPUART1;
  hlpuart1.Init.BaudRate = 115200;
  hlpuart1.Init.WordLength = UART_WORDLENGTH_8B;
  hlpuart1.Init.StopBits = UART_STOPBITS_1;
  hlpuart1.Init.Parity = UART_PARITY_NONE;
  hlpuart1.Init.Mode = UART_MODE_TX_RX;
  hlpuart1.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  hlpuart1.Init.OneBitSampling = UART_ONE_BIT_SAMPLE_DISABLE;
  hlpuart1.Init.ClockPrescaler = UART_PRESCALER_DIV1;
  hlpuart1.AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;
  if (HAL_UART_Init(&hlpuart1) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetTxFifoThreshold(&hlpuart1, UART_TXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetRxFifoThreshold(&hlpuart1, UART_RXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_DisableFifoMode(&hlpuart1) != HAL_OK)
  {
    Error_Handler();
  }
}

/**
  * @brief TIM2 CH1 PWM: 170 MHz / 170 = 1 MHz sayıcı, ARR 999 -> 1 kHz
  */
static void MX_TIM2_Init(void)
{
  TIM_ClockConfigTypeDef sClockSourceConfig = {0};
  TIM_MasterConfigTypeDef sMasterConfig = {0};
  TIM_OC_InitTypeDef sConfigOC = {0};

  htim2.Instance = TIM2;
  htim2.Init.Prescaler = 169;
  htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim2.Init.Period = PWM_PERIYOT;
  htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_ENABLE;
  if (HAL_TIM_PWM_Init(&htim2) != HAL_OK)
  {
    Error_Handler();
  }
  sClockSourceConfig.ClockSource = TIM_CLOCKSOURCE_INTERNAL;
  if (HAL_TIM_ConfigClockSource(&htim2, &sClockSourceConfig) != HAL_OK)
  {
    Error_Handler();
  }
  sMasterConfig.MasterOutputTrigger = TIM_TRGO_RESET;
  sMasterConfig.MasterSlaveMode = TIM_MASTERSLAVEMODE_DISABLE;
  if (HAL_TIMEx_MasterConfigSynchronization(&htim2, &sMasterConfig) != HAL_OK)
  {
    Error_Handler();
  }
  sConfigOC.OCMode = TIM_OCMODE_PWM1;
  sConfigOC.Pulse = 0;
  sConfigOC.OCPolarity = TIM_OCPOLARITY_HIGH;
  sConfigOC.OCFastMode = TIM_OCFAST_DISABLE;
  if (HAL_TIM_PWM_ConfigChannel(&htim2, &sConfigOC, TIM_CHANNEL_1) != HAL_OK)
  {
    Error_Handler();
  }
  HAL_TIM_MspPostInit(&htim2);
}

/**
  * @brief GPIO: B1 (PC13) giriş
  */
static void MX_GPIO_Init(void)
{
  GPIO_InitTypeDef GPIO_InitStruct = {0};

  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_GPIOF_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();

  GPIO_InitStruct.Pin = B1_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(B1_GPIO_Port, &GPIO_InitStruct);
}

/* USER CODE BEGIN 4 */

/* USER CODE END 4 */

void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  __disable_irq();
  while (1)
  {
  }
  /* USER CODE END Error_Handler_Debug */
}

#ifdef  USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line)
{
  (void)file;
  (void)line;
}
#endif /* USE_FULL_ASSERT */
