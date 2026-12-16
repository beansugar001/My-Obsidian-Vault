#include "power16.h"
#ifdef HOST_GPIO
#include "mock_gpio.h"
#else
#include "stm32f10x.h"
#define WRITE_PIN(value) (GPIOB->BSRR=(value))
#endif
#define EN (1u<<12)
#define BUS (3u<<13)
static int check(unsigned mask,unsigned expected){
    unsigned tries=512;
    while(tries--)if((GPIOB->IDR&mask)==expected)return 1;
    return 0;
}
int en_init_low(void){
    RCC->APB2ENR|=RCC_APB2ENR_IOPBEN;
    (void)RCC->APB2ENR;
    WRITE_PIN(EN<<16);
    GPIOB->CRH=(GPIOB->CRH&~0x000f0000u)|0x00020000u;
    return check(EN,0);
}
int en_write(unsigned on){
    if(on && (GPIOB->CRH & 0x000f0000u)!=0x00020000u)return 0;
    WRITE_PIN(on?EN:EN<<16);
    return check(EN,on?EN:0);
}
int hold_bus_low(void){
    WRITE_PIN(BUS<<16);
    GPIOB->CRH=(GPIOB->CRH&~0x0ff00000u)|0x02200000u;
    return check(BUS,0);
}
void release_bus(void){
    GPIOB->CRH=(GPIOB->CRH&~0x0ff00000u)|0x04400000u;
}
