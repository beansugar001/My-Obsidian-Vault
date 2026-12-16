#include "stm32f10x.h"
#include "power16.h"
/* 8 MHz HSE x9, no prescaler on AHB. Called from reset clock state only. */
static int start72(void){
    unsigned limit=2000000;
    if((RCC->CFGR&(RCC_CFGR_SW|RCC_CFGR_SWS|RCC_CFGR_HPRE)) || (RCC->CR & RCC_CR_PLLON)) return 0;
    RCC->CR|=RCC_CR_HSEON;
    while(!(RCC->CR&RCC_CR_HSERDY)) if(!--limit)return 0;
    FLASH->ACR=FLASH_ACR_PRFTBE|FLASH_ACR_LATENCY_2;
    RCC->CFGR=RCC_CFGR_PPRE1_DIV2|RCC_CFGR_ADCPRE_DIV6|RCC_CFGR_PLLSRC_HSE|RCC_CFGR_PLLMULL9;
    RCC->CR|=RCC_CR_PLLON;limit=2000000;
    while(!(RCC->CR&RCC_CR_PLLRDY)) if(!--limit)return 0;
    RCC->CFGR|=RCC_CFGR_SW_PLL;limit=2000000;
    while((RCC->CFGR&RCC_CFGR_SWS)!=RCC_CFGR_SWS_PLL) if(!--limit)return 0;
    return 1;
}
void SystemInit(void){ SCB->VTOR=0x20000000u; }
unsigned timer_check(Gate *);
typedef struct {
    unsigned magic,err,low1,high,low2,clockcfg;
    Gate samples[4];
} Report;
volatile Report selfreport;
int main(void){
    unsigned i;
    const unsigned reload[4]={287,575,143,287};
    const unsigned expect[4]={125000,62500,250000,125000};
    selfreport.magic=0x53544152;
    if(!en_init_low())selfreport.err|=1;
    release_bus();
    if(!start72())selfreport.err|=16;
    selfreport.clockcfg=RCC->CFGR;
    if(!selfreport.err){
        RCC->APB2ENR|=RCC_APB2ENR_TIM1EN|RCC_APB2ENR_IOPAEN;
        GPIOA->CRH=(GPIOA->CRH&~15u)|10u;
        RCC->APB2RSTR|=RCC_APB2RSTR_TIM1RST;
        RCC->APB2RSTR&=~RCC_APB2RSTR_TIM1RST;
        for(i=0;i<4;i++){
            Gate g={{0},0,0,0,0};
            unsigned hz;
            TIM1->CR1=0;TIM1->ARR=2*(reload[i]+1)-1;TIM1->PSC=0;
            TIM1->CCR1=reload[i]+1;TIM1->CCMR1=0x60;
            TIM1->CCER=1;TIM1->BDTR=0x8000;
            TIM1->EGR=TIM_EGR_UG;TIM1->CR1=TIM_CR1_CEN;
            hz=sample14(&g);
            TIM1->CR1=0;
            selfreport.samples[i]=g;
            if(hz+20<expect[i]||hz>expect[i]+20)selfreport.err|=(32u<<i);
        }
    }
    TIM1->BDTR=0;GPIOA->CRH=(GPIOA->CRH&~15u)|4u;
    selfreport.magic=0x444f4e45;
    for(;;)__NOP();
}
