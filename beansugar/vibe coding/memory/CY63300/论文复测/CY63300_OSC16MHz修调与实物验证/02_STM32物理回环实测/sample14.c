#include "stm32f10x.h"
#include "gate.h"
static unsigned gate_read(Gate *g,unsigned internal){
    unsigned s,last,now,i,prev,x,dt,edge,until,gap=0,limit=GATE_TICKS;
    unsigned mask=RCC_CFGR_SWS|RCC_CFGR_HPRE|RCC_CFGR_PLLSRC|RCC_CFGR_PLLXTPRE|RCC_CFGR_PLLMULL;
    if((RCC->CFGR&mask)!=(RCC_CFGR_SWS_PLL|RCC_CFGR_PLLSRC_HSE|RCC_CFGR_PLLMULL9)
       || !(RCC->APB2ENR & RCC_APB2ENR_IOPBEN) || ((GPIOB->CRH>>24)&15)!=4){
        g->status=7;return 0;
    }
    CoreDebug->DEMCR|=CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CTRL|=DWT_CTRL_CYCCNTENA_Msk;
    prev=internal?((TIM2->CNT&1u)<<14):GPIOB->IDR;
    s=last=DWT->CYCCNT;
    for(i=0;i<10;i++){
        edge=0;until=(i+1)*PART;
        do{
            x=internal?((TIM2->CNT&1u)<<14):GPIOB->IDR;
            now=DWT->CYCCNT;
            dt=now-last;last=now;
            if(dt>gap)gap=dt;
            if(!--limit || dt>96){g->status=3;return 0;}
            edge+=((prev&~x)>>14)&1u;prev=x;
        }while((unsigned)(now-s)<until);
        g->edges[i]=edge;
    }
    g->elapsed=now-s;g->maxgap=gap;
    return evaluate(g)==1?g->raw:0;
}

unsigned sample14(Gate *g){return gate_read(g,0);}
unsigned timer_check(Gate *g){return gate_read(g,1);}
