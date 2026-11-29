# Digital design manual extracts

Source: `D:\project\RISCV-63300\数字设计文档.pdf`
Pages: 147

## I2C

### PDF page 4

DESKTOP-0N2VR55
2025-12-29 14:38:54 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 3 / 146 页 
4.3.2 Direction Register - GPIODIR ................................. 错误!未定义书签。 
4.3.3 Interrupt Enable Register – GPIOIE ....................... 错误!未定义书签。 
4.4 I2C Slave ........................................................................... 错误!未定义书签。 
4.4.1 中断说明 ............................................................. 错误!未定义书签。 
4.4.2 I2C FeedBack DELAY说明 ..................................... 错误!未定义书签。 
4.5 Global sfr .......................................................................... 错误!未定义书签。 
4.6 DMA ............................................................................................................... 31 
4.6.1 简介 ..................................................................... 错误!未定义书签。 
4.6.2 操作模式 ............................................................. 错误!未定义书签。 
4.6.2.1 Independent mode .................................... 错误!未定义书签。 
4.6.2.2 Joint mode ................................................. 错误!未定义书签。 
4.6.3 功能实现 ............................................................. 错误!未定义书签。 
4.6.3.1 DMA commands......................................... 错误!未定义书签。 
4.6.3.2 DMA command lists ................................... 错误!未定义书签。 
4.6.3.3 Peripheral control .................................................................... 36 
4.6.3.4 Arbitration .................................................. 错误!未定义书签。 
4.6.3.5 Tokens ........................................................ 错误!未定义书签。 
4.6.3.6 Block transfer ............................................. 错误!未定义书签。 
4.6.3.7 Block scatter gather ................................... 错误!未定义书签。 
4.6.3.8 Peripheral block transfer ............................ 错误!未定义书签。 
4.6.3.9 Scheduled channels ................................... 错误!未定义书签。 
4.6.3.10 Interrupt depth ........................................ 错误!未定义书签。 
4.6.3.11 Software control of peripheral request ... 错误!未定义书签。 
4.6.3.12 Multiple processor control....................... 错误!未定义书签。 
4.6.3.13 AHB timeouts ........................................... 错误!未定义书签。 
4.6.3.14 Watchdog timer ....................................... 错误!未定义书签。 
4.6.3.15 Internal Clock gating ................................ 错误!未定义书签。 
4.6.3.16 Multiple output port control ................... 错误!未定义书签。 
4.6.3.17 Core 1 clock divider .................................. 错误!未定义书签。 
4.6.3.18 AHB port mux ........................................... 错误!未定义书签。 
4.6.3.19 Endianness byte swapping ....................... 错误!未定义书签。 
4.6.4 配置流程 ............................................................. 错误!未定义书签。 
4.6.4.1 Configure and start a channel .................... 错误!未定义书签。 
4.6.4.2 Pause and resume ...................................... 错误!未定义书签。 
4.6.4.3 Restart ........................................................ 错误!未定义书签。 
4.6.4.4 Interrupt handling ...................................... 错误!未定义书签。 
4.6.5 寄存器表 ........................................................................................... 40 
4.7 AES ................................................................................... 错误!未定义书签。 
4.8 SHA ................................................................................... 错误!未定义书签。 
4.9 DES ................................................................................... 错误!未定义书签。 
4.10 Analog Configuration ..................................................... 错误!未定义书签。

### PDF page 7

DESKTOP-0N2VR55
2025-12-29 14:38:56 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 6 / 146 页 
外设部分 I2C 
支持master/slave模式， i2c时钟分频， 7bit/10bit
地址等模式 
 SPI0/SPI1 
支持 master/slave 模式， spi 时钟分频， CPOL/CPHA
等模式 
 GPIO 
4 组 gpio，可选电平，边沿触发中断，可选中断极
性 
 WDT 可产生中断及系统复位 
 CRC 权值16’H8408,（crc[15:0]=+x^3+x^10+x^15+x^16;） 
 UART0 波特率可配置的串口通信模块 
 LPUART 低功耗串口通信模块 
 ONEWIRE 单线模块 
 RTC 带数字校准的年月日时分秒计数器 
 TRNG 随机数模块 
 HASH 哈希模块 
 PKE 公用密钥加解密模块 
 SKE 对称密钥加解密模块 
 FD\TD\PVD 频率检测\温度检测\电压检测模块 
 PUF TOP_protect 顶覆防护 
 
1.3.2 体系架构 
架构图

### PDF page 9

DESKTOP-0N2VR55
2025-12-29 14:38:57 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 8 / 146 页 
1 GPIO 0x40000000(APB 0) 
2 RTC 0x40000800(APB 1) 
3 IWDG 0x40001000(APB 2) 
4 WWDG 0x40001400(APB 3) 
5 TIM 0x40001C00(APB 4) 
6 I2C 0x40002800(APB 5) 
7 SPI0 0x40003000(APB 6) 
8 SPI1 0x40003400(APB 7) 
9 UART 0x40003C00(APB 8) 
10 LPUART 0x40004000(APB 9) 
11 Onewire 0x40004800(APB 10)  
12 FVT 0x40005000(APB 11)  
13 random_clk 0x40005800(APB 12)  
14 DMA 0x40020000(AHB 0) 
15 ANA_TRIM 0x40021000(AHB 2) 
16 SYS_CTL 0x40021800(AHB 3) 
17 FLASH_CTL 0x40022000(AHB 4) 
18 CRC 0x40022800(AHB 5) 
19 TRNG 0x40023000(AHB 6) 
20 HASH 0x40024000(AHB 7) 
21 PKE 0x40026000(AHB 8) 
22 SKE 0x40030000(AHB 9) 
23 PUF 0x40040000(AHB 10)  
24 CJ_ENC 0x40050000(AHB 11)  
25 CJ_DEC 0x40060000(AHB 12)  
26 CJ_EFUSE 0x40070000(AHB 12)  
 
2、 CPU 
本章介绍 CM0  CPU的寻址模式、操作方法和指令系统。 
 
3、 系统架构说明 
3.1 Reset 
RESET_n, 是由POR 模块产生的一个异步的上电复位。 
系统内部Reset 信号， 由RESET_n和外部RESET PIN异步复位， 通过三级DFF（如
下图）同步到主时钟的复位方式来满足CDC时序。

### PDF page 12

DESKTOP-0N2VR55
2025-12-29 14:38:58 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 11 / 146 页 
OSC32KbufMclk_o_tempMclk_to_randomMclk_o_tempClk_randomgateEn_form_randomMclk_o（加扰）
Mclk2fclkDiv2/../128Fclk_div_oswitchFclk_swbufFclk_oCortexm0_pmugategategate
DCLKHCLKSCLK
Div2/4/8PCLK
Div8stclken
rstgen
AHB BUSAPB BRIDGESRAM C
CORE
EFC
gateClk_dataramgateClk_crcgateClk_bootgateClk_efc_reggateClk_trnggateClk_hashgateClk_pkegateClk_skegateClk_puf
gateClk_rtc_rcl
gateClk_iwdg_rclgateClk_lpuart_rcl
gateClk_gpiogateClk_i2cgateClk_rtcgateClk_fvtgateClk_randomgateClk_wdtgateClk_spi1gateClk_uart0gateClk_onewiregateClk_lpuartgateClk_spi
muxClk_lpuart_rclClk_lpuartLpclk_uart
gateDivRtc_clk
mux
OSCswitch
 
 
3.2.2 CLOCK DOMAIN 
内部CMU模块根据主系统时钟产生各个子模块的时钟，均跟主系统时钟同步。

### PDF page 15

DESKTOP-0N2VR55
2025-12-29 14:38:59 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 14 / 146 页 
加载 
 
3.3.1.1 Flash Main Memory 
Flash 的主扇区头64KB用作system memory， 剩余192KB全部用作 user memory, 具体大小由软件自行分配。
起始地址是：0x0，结束地址是 0x3FFFF（不包含所有NVR区） 。 
Flash Memroy 即可以用作存储代码， 也可以存储数据，字或字节查找表可以存储在Flash Memroy 中，在
使用前无需转存到DataRAM。 
 
3.3.1.2 Flash NVR Memory 
Flash的NVR0为configuration NVR，用户不可访问。 
3.3.2 DataRAM 
DATARAM的大小为128KB 
3.3.3 Peripheral Modules 
 
NO 外设 基地址 
1 GPIO 0x40000000(APB 0) 
2 RTC 0x40000800(APB 1) 
3 IWDG 0x40001000(APB 2) 
4 WWDG 0x40001400(APB 3) 
5 TIM 0x40001C00(APB 4) 
6 I2C 0x40002800(APB 5)

### PDF page 17

DESKTOP-0N2VR55
2025-12-29 14:38:59 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 16 / 146 页 
Vector Drive Source Comment 
IRQ[31]   
IRQ[30]   
IRQ[29]   
IRQ[28]   
IRQ[27]   
IRQ[26]   
IRQ[25]   
IRQ[24]   
IRQ[23]   
IRQ[22] CJ_DEC   
IRQ[21] CJ_ENC  
IRQ[20] ske  
IRQ[19] pke  
IRQ[18] hash  
IRQ[17] trng  
IRQ[16] dma  
IRQ[15] Clk_random  
IRQ[14] FVT_det  
IRQ[13] onewire  
IRQ[12] lpurat  
IRQ[11] uart  
IRQ[10] spi1  
IRQ[9] spi0  
IRQ[8] i2c   
IRQ[7] wwdg

### PDF page 23

DESKTOP-0N2VR55
2025-12-29 14:39:00 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 22 / 146 页 
[17] reserved RO  1’b0  
[16] dma_hclken RW  1‘b0 
1: dma clock enable 
0: dma clock disable 
[15] reserved RO  1’b0  
[14] 
iwdg_osc32k_cl
ken 
RW 1’b0 
1:iwdg 32k clock enable 
0:iwdg 32k clock disable 
[13] 
rtc_osc32k_clke
n 
RW 1‘b0 
1: rtc 32k clock enable 
0: rtc 32k clock disable 
[12] clk_random_pcl
ken 
RW 1‘b0’ 1: Clk_random clock enable 
0: Clk_random clock disable 
[11] fvt_pclken RW  1‘b0’ 
1: fvt clock enable 
0: fvt clock disable 
[10] onewire_pclken RW 1‘b0’ 
1: onewire clock enable 
0: onewire clock disable 
[9] lpuart_pclken RW  1‘b0’ 
1: lpuart clock enable 
0: lpuart clock disable 
[8] uart_pclken RW  1‘b0’ 
1: uart clock enable 
0: uart clock disable 
[7] spi1_pclken RW  1‘b0’ 
1: spi1 clock enable 
0: spi1 clock disable 
[6] spi0_pclken RW  1‘b0’ 1: spi0 clock enable 
0: spi0 clock disable 
[5] I2c_pclken RW  1‘b0 
1: i2c clock enable 
0: i2c clock disable 
[4] reserved RO 1’b0  
[3] wwdg_pclken RW  1‘b0 
1: wdg1 clock enable 
0: wdg1 clock disable 
[2] iwdg_pclken RW  1‘b0 
1: wdg0 clock enable 
0: wdg0 clock disable 
[1] rtc_pclk_en RW  1’b0 
1: rtc clock enable 
0: rtc clock disable 
[0] gpio_pclken RW  1‘b0 
1: gpio clock enable 
0: gpio clock disable 
0x10 PERI_RST 
[31:2
9] 
reserved RO  3’b0  
[28] cj_efuse_sofrst RW 1’b0 
1: cj_efuse soft rst enable 
0: cj_efuse soft rst disable 
[27] cj_dec_sofrst 
 
RW 
1’b0 
1: cj_dec soft rst enable 
0: cj_dec soft rst disable

### PDF page 24

DESKTOP-0N2VR55
2025-12-29 14:39:00 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 23 / 146 页 
[26] cj_enc_sofrst RW  1’B0 
1: cj_enc soft rst enable 
0: cj_enc soft rst disable 
[25] puf _sofrst RW  1’b0 
1: puf soft rst enable 
0: puf soft rst disable 
[24] ske _sofrst RW  1’b0 
1: ske soft rst enable 
0: ske soft rst disable 
[23] pke _sofrst RW  1’b0 
1: pke soft rst enable 
0: pke soft rst disable 
[22] hash _sofrst RW  1’b0 
1: hash soft rst enable 
0: hash soft rst disable 
[21] trng _sofrst RW  1’b0 1: trng soft rst enable 
0: trng soft rst disable 
[20] crc_sofrst RW  1‘b0 
1: crc soft rst enable 
0: crc soft rst disable 
[19] flsc_sofrst RW  1‘b0 
1: flash ctrl soft rst enable 
0: flash ctrl soft rst disable 
[18] reserved RO  1’b0  
[17] reserved RO  1’b0  
[16] dma_sofrst RW  1‘b0 
1: dma soft rst enable 
0: dma soft rst disable 
[15:1
3] 
reserved RO  3’b0  
[12] 
clk_random_sof
rst 
RW 1‘b0’ 
1: clk_random soft rst enable 
0: clk_random soft rst disable 
[11] fvt_sofrst RW  1‘b0’ 1: fvt soft rst enable 
0: fvt soft rst disable 
[10] onewire_sofrst RW  1‘b0’ 
1: onewire soft rst enable 
0: onewire soft rst disable 
[9] lpuart_sofrst RW  1‘b0’ 
1: lpuart soft rst enable 
0: lpuart soft rst disable 
[8] uart_sofrst RW  1‘b0’ 
1: uart soft rst enable 
0: uart soft rst disable 
[7] spi1_sofrst RW  1‘b0’ 
1: spi1 soft rst enable 
0: spi1 soft rst disable 
[6] spi0_sofrst RW  1‘b0’ 
1: spi0 soft rst enable 
0: spi0 soft rst disable 
[5] I2c_sofrst RW  1‘b0 
1: i2c soft rst enable 
0: i2c soft rst disable 
[4] reserved RO 1’b0 1: timer soft rst enable

### PDF page 26

DESKTOP-0N2VR55
2025-12-29 14:39:00 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 25 / 146 页 
[2] 
Trng_bypass_e
s 
WR 1’b0  
[1] 
Trng_skip_start
up 
WR 1’b0  
[0] Trng_sclk_sel WR  1’b0  
0x28 JTAG_EN [31:0]  Jtag_en_reg WO  32’b0 
First write jtag_en_reg=0xae3847f2 
Second write jtag_en_reg=0x3716ca98, 
If these 2 step is within 512 pclk cycles, 
then 
 jtag will be connectable again 
absolutely. 
This offset only can be seen by chipjet 
0x2c SYS_IRQ_FLAG [31:8]  reserved RO  24’h0 
该寄存器仅 RISCV 版本的
TINY_MASTER（杭电处理器需要改功
能） 
  [7] ske_irq RO  1’b0  
  [6] pke_irq RO  1’b0  
  [5] hash_irq RO  1’b0  
  [4] trng_irq RO  1’b0  
  [3] i2c_int RO  1’b0  
  [2] rtc_int1 RO  1’b0  
  [1] gpio_int1 RO  1’b0  
  [0] gpio_int0 RO  1’b0  
 
4.2.1 RISCV 版本修改系统时钟频率说明（仅RISCV 玄铁E902版本
需要此设置） 
RISCV 版本与ARM 系统时钟频率有所区别，RISCV 版本需要软件设计人员先将
系统时钟频率相关TRIM寄存器修改，然后将SYSCTL_CR0 寄存器osc_ch_req 置
1。 
Step1：修改系统时钟频率。 
Step2：将SYSCTL_CR0 寄存器osc_ch_req 置1  
4.3 GPIO 
CY63300 自带3组gpio，每组6个gpio。每个gpio包含1个独立的I/O pins. 每
一个I/O pins 可独立的配置为 Input 或Output， 或者模拟type。 
3组gpio分别位于基址0x40000000,0x40000100,0x40000200每组编程接口如下： 
Name Description Offset Initial  
Value R/W 
Access 
Size/bi
t

### PDF page 117

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 116 / 146 页 
interrupt flag） 
当计数器值达到 0x40 时此位由硬件置 1。
它必须有软件通过写入 0 来清零。写入 1 不起
作用。如果不使能中断，此位也会被置 1。 
                                                                                                                              
 
4.19 I2C 
4.19.1 MODULE_CTRL 
Offset:0x0 
All of sub modules (TX FIFO, RX FIFO, I2C) are controlled by this register. 
Field Name Default Access Description 
31: 4  0x0 RO Reserved. 
3 RX_FIFO_EN 0x0 R/W RX FIFO enable controller. 
0x0: disable RX FIFO. 
0x1: enable RX FIFO. 
2 TX_FIFO_EN 0x0 R/W TX FIFO enable controller. 
0x0: disable TX FIFO. 
0x1: enable TX FIFO. 
1 RESERVED 0x1 RO  
0 I2C_EN 0x0 R/W 0x0: disable I2C module. 
0x1: enable I2C module. 
 
4.19.2 TX_FIFO 
Offset:0x8 
The TX data is stored in this FIFO, then the I2C will read from this FIFO, and send the data. 
Field Name Default Access Description 
31: 16  0x0 RO Reserved. 
9 RESTART  WO Restart control in master mode 
8 R/W_CONTROL  WO R/W bit control in master mode 
1-R;0-W 
7: 0 TX_DATA  WO Transmitting data 
 
4.19.3 RX_FIFO 
Offset:0x8 
If I2C received the data, the I2C will store the data into RX FIFO. 
Field Name Default Access Description

### PDF page 118

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 117 / 146 页 
31: 16  0x0 RO Reserved. 
7: 0 RX_DATA  RO Received data 
 
4.19.4 FIFO_STA 
Offset:0xc 
This register lists the FULL or EMTPY data counter status for TX and RX FIFO. 
Field Name Default Access Description 
31: 20  0x0 RO Reserved. 
19: 16 RX_NUM 0x0 RO The counter indicates how many data word is stored 
in the RX FIFO. 
15: 12  0x0 RO Reserved. 
11: 8 TX_NUM 0x0 RO The counter indicates how many data words is stored 
in the TX FIFO. 
7: 4  0x0 RO Reserved. 
3 RX_FULL 0x0 RO 0x0: the TX FIFO is not full. 
0x1: the RX FIFO is full. 
2 RX_EMPTY 0x1 RO 0x0: the RX FIFO is not empty. 
0x1: the RX FIFO is empty 
1 TX_FULL 0x0 RO 0x0: the TX FIFO is not full 
0x1: TX FIFO is full 
0 TX_EMPTY 0x1 RO 0x0: the TX FIFO is not empty. 
0x1: the TX FIFO is empty 
 
4.19.5 CLK_DIV0 
Offset:0x10 
The clock divider register. in I2C mode, the register sets the SCL clock high-period count. 
Field Name Default Access Description 
31: 24  0x0 RO Reserved. 
23: 0 CLK_DIV0 0x20 R/W System clock divided register. 
I2C: the register sets SCL clock high-period count.  
FSCL = FPCLK/(CLK_DIV0+CLK_DIV1+2) 
 
4.19.6 CLK_DIV1 
Offset:0x14 
the register set the I2C SCL clock low-period count. 
Field Name Default Access Description 
31: 24  0x0 RO Reserved.

### PDF page 119

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 118 / 146 页 
23: 0 CLK_DIV1 0x30 R/W I2C: sets SCL clock low-period counter. 
 
4.19.7 I2C_MODE 
Offset:0x20 
The I2C can work in only one mode of two (master or slave) mode. 
Field Name Default Access Description 
31: 1  0x0 RO Reserved. 
0 MS_MODE 0x1 R/W 0x0: I 2CS mode. 
0x1: I2CM mode. 
 
4.19.8 I2C_ADDR 
Offset:0x24 
Both I2CM and I2CS use this register as I2CS address. 
Field Name Default Access Description 
31: 10  0x0 RO Reserved. 
9: 0 I2C_ADDR 0x133 R/W The 10-bit I 2C slave address. 
Note: when in 7-bit address mode, bit6:bit3 == 4’b1111 or 4’b0000 is for future use. If user configure, it can trigger a AERR 
interrupt. 
 
4.19.9 I2CM_CTRL 
Offset:0x28 
The I2CM will implement I2C protocol in I2CM mode by configure this control register. 
Field Name Default Access Description 
31: 5  0 RO Reserved. 
4 GCALL 0x0 R/W 0x0: the first address is not general call address 
0x1: the first address is general call address 
If user want to use the general call address, he has to 
clear the control bit of ADDR_MODE. 
3 SBYTE 0x0 R/W 0x0: do not generate START byte. 
0x1: generate START byte. 
2 HS_MODE 0x0 R/W High speed mode. 
1 STOP 0x0 R/W 0: if TX FIFO is empty, the I 2CM holds SCL low. 
1: if TX FIFO is empty, the I2CM terminates transfer, 
then generating STOP condition. 
0 ADDR_MODE 0x0 R/W 0: 7-bit address mode. 
1: 10-bit address mode.

### PDF page 120

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 119 / 146 页 
If both of GCALL and ADDR_MODE is set by “1”, 
I2CM only work in 10-bit I2C address mode. 
 
4.19.10 I2CM_CODE 
Offset:0x2c 
The I2C master code is used in high-speed mode. 
Field Name Default Access Description 
31: 3  0x0 RO Reserved. 
2: 0 MCODE 0x1 R/W I 2CM code. 
 
4.19.11 I2CS_CTRL 
Offset:0x30 
Many special I2C protocol can be configured by this control register. 
Field Name Default Access Description 
31: 1  0x0 RO Reserved. 
0 GCALL_MODE 0x0 R/W 0x0: receive general call data. 
0x1: don’t receive the data of general call. 
 
4.19.12 I2C_FM_DIV 
Offset:0x34 
The I2C fast mode divisor. this divisor is used in I2C master code and START byte transfer. 
Field Name Default Access Description 
31: 8  0x0 RO Reserved. 
7: 0 I2C_FM_DIV 0x5 R/W The I 2C fast mode divisor. 
 
4.19.13 I2C_HOLD 
Offset:0x38 
This register controls the amount of hold time on the SDA signal after a negative of SCL in both master and slave mode. 
Field Name Default Access Description 
31: 8  0x0 RO Reserved. 
7: 0 I2C_HOLD 0x5 R/W The I 2C hold time register. The hold time after SCL 
fall edge, used in both I2CM and I2CS. 
TI2C_HOLD = (I2C_HOLD+1)*TPCLK 
TPCLK: the PCLK period. 
 
4.19.14 I2C_STA

### PDF page 121

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 120 / 146 页 
Offset:0x3c 
I2CM and I2CS state of working can be found in this state register. 
Field Name Default Access Description 
31: 9  0x0 RO Reserved. 
8 I2CS_WORK 0x0 RO 1’b0: I 2C slave is idle. 
1’b1: I2C slave is active. 
7: 2  0x0 RO Reserved. 
1 I2CM_DATA 0x0 RO If this bit equal 1’b1 that indicates I2C master is 
transmitting or receiving data. 
0 I2CM_WORK 0x0 RO 1’b0: I 2C master is idle. 
1’b1: I2C master is active. 
 
4.19.15 INTR_CTRL 
Offset:0x4c 
This register controls the threshold value for the transmit and receive FIFO memory. 
Field Name Default Access Description 
31: 17  0x0 RO Reserved. 
16 TH_MODE 0x0 R/W 0x1: not less than threshold. 
0x0: not larger than threshold. 
15: 10  0x0 RO Reserved. 
9: 8 RX_FIFO_TH 0x1 R/W RX FIFO threshold level control bits. If the received 
data in RX FIFO equal the threshold value, an interrupt 
will be generated. 
0x1: 4-bye data 
0x2: 8-byte data 
0x3: 12-byte data 
7: 2  0x0 RO Reserved. 
1: 0 TX_FIFO_TH 0x1 R/W TX FIFO threshold control bits. 
0x1: 4-byte 
0x2: 8-byte 
0x3: 12-byte 
 
4.19.16 INTR_EN 
Offset:0x50 
the interrupt can be enable by set the control bit. 
Field Name Default Access Description 
31: 19  0x0 RO Reserved. 
18  0x0 RO Reserved

### PDF page 122

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 121 / 146 页 
17  0x0 R/W The interrupt enable control bit. 
0x0: disable the interrupt. 
0x1: enable the interrupt. 
16 I2C_AERR_EN 0x0 R/W 
15 I2CS_GCALL_EN 0x0 R/W 
14 I2CM_LOSE_ARBI_EN 0x0 R/W 
13 I2C_NACK_EN 0x0 R/W 
12 I2C_STOP_EN 0x0 RO 
11  0x0 RO Reserved 
10  0x0 RO Reserved 
9 RX_WERR_EN 0x0 R/W The interrupt enable control bit. 
0x0: disable the interrupt. 
0x1: enable the interrupt. 
8 RX_RERR_EN 0x0 R/W 
7 RX_FULL_EN 0x0 R/W 
6 RX_EMPTY_EN 0x0 R/W 
5 RX_THOLD_EN 0x0 R/W 
4 TX_WERR_EN 0x0 R/W 
3 TX_RERR_EN 0x0 R/W 
2 TX_FULL_EN 0x0 R/W 
1 TX_EMPTY_EN 0x0 R/W 
0 TX_THOLD_EN 0x0 R/W 
 
4.19.17 INTR_STA 
Offset:0x54 
which interrupt will be found in this register, all the state of the interrupt can be masked. 
Field Name Default Access Description 
31: 19  0x0 RO Reserved. 
18  0x0 RO See “RAW_INTR_STA” on page 35 for a detailed 
description of these bits. 17  0x0 RO 
16 I2C_AERR 0x0 RO 
15 I2CS_GCALL 0x0 RO 
14 I2CM_LOSE_ARBI 0x0 RO 
13 I2C_NACK 0x0 RO 
12 I2C_STOP 0x0 RO 
11  0x0 RO Reserved. 
10  0x0 RO Reserved. 
9 RX_WERR 0x0 RO See “RAW_INTR_STA” on page 35 for a detailed 
description of these bits. 8 RX_RERR 0x0 RO 
7 RX_FULL 0x0 RO 
6 RX_EMPTY 0x0 RO 
5 RX_THOLD 0x0 RO 
4 TX_WERR 0x0 RO

### PDF page 123

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 122 / 146 页 
Field Name Default Access Description 
3 TX_RERR 0x0 RO 
2 TX_FULL 0x0 RO 
1 TX_EMPTY 0x0 RO 
0 TX_THOLD 0x0 RO 
 
4.19.18 RAW_INTR_STA 
Offset:0x58 
The raw of interrupts status register. 
Field Name Default Access Description 
31: 19  0x0 RO Reserved. 
18  0x0 RO Reserved. 
17  0x0 RO  
16 RAW_I2C_AERR 0x0 RO If the I2C_ADDR is loaded a reserved address or 
a special address in 7-bit address mode, the 
I2CM will generate a interrupt. 
15 RAW_I2CS_GCALL 0x0 RO When the I2CS received a general call, the 
interrupt will be generated. 
14 RAW_I2CM_LOSE_ARBI 0x0 RO When the I2CM loses arbitration, the interrupt 
will be generated. 
13 RAW_I2C_NACK 0x0 RO The interrupt will generated either the I2CM or 
I2CS receives NACK. 
12 RAW_I2C_STOP 0x0 RO The interrupt will be generated when the I2CM 
or I2CS finished working before the FSM enter 
the IDLE state. 
11  0x0 RO Reserved. 
10  0x0 RO Reserved. 
9 RAW_RX_WERR 0x0 RO The interrupt will be generated, when the RX 
FIFO is written after the RX FIFO is full. 
8 RAW_RX_RERR 0x0 RO The interrupt will be generated, when the RX 
FIFO is read after the RX FIFO is empty. 
7 RAW_RX_FULL 0x0 RO The interrupt will be generated when RX FIFO is 
full. 
6 RAW_RX_EMPTY 0x0 RO The interrupt will be generated when RX FIFO is 
empty. 
5 RAW_RX_THOLD 0x0 RO TH_MODE = 0 (TH_MODE is field of 
INTR_CTRL register) 
The interrupt will be generated, when the RX 
FIFO depth of data not larger than threshold

### PDF page 124

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 123 / 146 页 
Field Name Default Access Description 
value of RX_FIFO_TH (the field in 
INTR_CTRL register).  
TH_MODE = 1 
The interrupt will be generated, when the RX 
FIFO depth of data not less than threshold value 
of RX_FIFO_TH. 
4 RAW_TX_WERR 0x0 RO The interrupt will be generated, when the TX 
FIFO is written after the TX FIFO is full. 
3 RAW_TX_RERR 0x0 RO The interrupt will be generated, when the TX 
FIFO is read after the TX FIFO is empty. 
2 RAW_TX_FULL 0x0 RO The interrupt will be generated when TX FIFO is 
full. 
1 RAW_TX_EMPTY 0x0 RO The interrupt will be generated when TX FIFO is 
empty. 
0 RAW_TX_THOLD 0x0 RO TH_MODE = 0 
The interrupt will be generated, when the TX 
FIFO depth of data not larger than threshold 
value of TX_FIFO_TH (the field in 
INTR_CTRL register). 
TH_MODE = 1 
The interrupt will be generated, when the TX 
FIFO depth of data not less than threshold value 
of TX_FIFO_TH. 
 
4.19.19 INTR_UNMASK 
Offset:0x5c 
the interrupt can be masked by this control register. 
Field Name Default Access Description 
31: 19  0x0 RO Reserved. 
18  0x0 R/W Interrupt unmask register 
0x0: masked 
0x1: unmasked. 
17  0x0 R/W 
16 I2C_AERR_MASK 0x0 R/W 
15 I2CS_GCALL_MASK 0x0 R/W 
14 I2CM_LOSE_ARBI_MASK 0x0 R/W 
13 I2C_NACK_MASK 0x0 R/W 
12 I2C_STOP_MASK 0x0 RO 
11  0x0 RO Reserved. 
10  0x0 RO Reserved.

### PDF page 125

DESKTOP-0N2VR55
2025-12-29 14:39:22 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 124 / 146 页 
Field Name Default Access Description 
9 RX_WERR_MASK 0x0 R/W Interrupt unmask register 
0x0: masked 
0x1: unmasked. 
8 RX_RERR_MASK 0x0 R/W 
7 RX_FULL_MASK 0x0 R/W 
6 RX_EMPTY_MASK 0x0 R/W 
5 RX_THOLD_MASK 0x0 R/W 
4 TX_WERR_MASK 0x0 R/W 
3 TX_RERR_MASK 0x0 R/W 
2 TX_FULL_MASK 0x0 R/W 
1 TX_EMPTY_MASK 0x0 R/W 
0 TX_THOLD_MASK 0x0 R/W 
 
4.19.20 INTR_CLR 
Offset:0x60 
the control register be use to clear interrupt. 
Field Name Default Access Description 
31: 19  0x0 RO Reserved. 
18  0x0 WO Reserved. 
17  0x0 WO  
16 I2C_AERR_CLR 0x0 WO Write 1’b1 to clear the RAW_I2C_AERR 
interrupt of the RAW_INTR_STA register. 
15 I2CS_GCALL_CLR 0x0 WO Write 1’b1 to clear the RAW_I2CS_GCALL 
interrupt of the RAW_INTR_STA register. 
14 I2CM_LOSE_ARBI_CLR 0x0 WO Write 1’b1 to clear the 
RAW_I2CM_LOSE_ARBI interrupt of the 
RAW_INTR_STA register. 
13 I2C_NACK_CLR 0x0 WO Write 1’b1 to clear the RAW_I2C_NACK 
interrupt of the RAW_INTR_STA register. 
12 I2C_STOP_CLR 0x0 WO Write 1’b1 to clear the RAW_I2C_STOP 
interrupt of the RAW_INTR_STA register. 
11  0x0 WO Reserved. 
10  0x0 WO Reserved. 
9 RX_WERR_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_WERR 
interrupt of the RAW_INTR_STA register. 
8 RX_RERR_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_RERR 
interrupt of the RAW_INTR_STA register. 
7 RX_FULL_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_FULL 
interrupt of the RAW_INTR_STA register. 
6 RX_EMPTY_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_EMPTY

### PDF page 127

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 126 / 146 页 
 
4.20.3 RX_FIFO 
Offset:0x8 
If I2C received the data, the SPI will store the data into RX FIFO 16x16bits. 
Field Name Default Access Description 
31: 16  0x0 RO Reserved. 
15: 0 RX_DATA  RO Received data 
 
4.20.4 FIFO_STA 
Offset:0xc 
This register lists the FULL or EMTPY data counter status for TX and RX FIFO. 
Field Name Default Access Description 
31: 20  0x0 RO Reserved. 
19: 16 RX_NUM 0x0 RO The counter indicates how many data word is stored 
in the RX FIFO. 
15: 12  0x0 RO Reserved. 
11: 8 TX_NUM 0x0 RO The counter indicates how many data words is stored 
in the TX FIFO. 
7: 4  0x0 RO Reserved. 
3 RX_FULL 0x0 RO 0x0: the TX FIFO is not full. 
0x1: the RX FIFO is full. 
2 RX_EMPTY 0x1 RO 0x0: the RX FIFO is not empty. 
0x1: the RX FIFO is empty 
1 TX_FULL 0x0 RO 0x0: the TX FIFO is not full 
0x1: TX FIFO is full 
0 TX_EMPTY 0x1 RO 0x0: the TX FIFO is not empty. 
0x1: the TX FIFO is empty 
 
4.20.5 CLK_DIV0 
Offset:0x10 
The clock divider register. in the SPI mode, the register sets the SCK clock period count. 
Field Name Default Access Description 
31: 24  0x0 RO Reserved. 
23: 0 CLK_DIV0 0x20 R/W System clock divided register. 
SPI: divider for SCK clock. 
FSCK = FPCLK/（CLK_DIV0+2), CLK_DIV0 is even value 
注意：系统时钟60M，作为slave模式，master发送最大sclk不要超过5M。内部有做异步处理需要消耗。

### PDF page 145

DESKTOP-0N2VR55
2025-12-29 14:39:26 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 144 / 146 页 
MUX） 
20 PAD15 I/O 可选 通用GPIO（和其他功能接口
MUX） 
 
 
6.2 IO 功能复用 
 
端口 复用function 复用debug功能 复用flash bist 
    
    
数字管脚复用关系如下表： 
每组gpio第一个pad由Gpiox_afr1_type[2:0]控制，第二个pad由Gpiox_afr1_type[5:3]控制，以此类推，第
六个pad由Gpiox_afr1_type[17:15]控制。 
寄 存
器 
复用function（ARM版本） 复用bist 复用
sdebug 
pin 0 1 2 3 4 5 6 7   
Pad0  I2c_scl (i)） Uart0_tx （o） LpUart_tx
（o） 
Rtc_1hz_clk
（o） 
F_D（频率检测）(i) Gpioa[0] Trng_Ro_clk0 Bistda sdebug_sd
a 
Pad1  I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - F_D（频率检测）(i) Gpioa[1] Trng_Ro_clk1 Bisttck sdebug_scl 
Pad2 Gpioa[2] OneWire io) PG TH TL VH VL Trng_Ro_clk2 -  
Pad3  F_D（频率检测）
(i) 
Rtc_1hz_clk
（o） 
- Gpioa[3] Trng_Ro_o
ut0 
Trng_
Ro_ou
t1 
Trng_Ro_
out2 
-  
Pad4 Swdio I2c_scl(i) Uart0_tx（o） LpUart_tx(o) Rtc_1hz_clk
（o） 
- Gpioa[4] Trng_Ro_clk3 -  
Pad5 swclk I2c_sda(io) Uart0_rx(i) LpUart_rx(i) Rtc_1hz_clk
（o） 
- Gpioa[5] Trng_Ro_
out3 
-  
Pad6 Gpiob[0] LpUart_tx（o） I2c_scl(i) Uart0_tx F_D(i)  - - -  
Pad7 Gpiob[1] LpUart_rx(i) I2c_sda(io) Uart0_rx(i) F_D(i) - - - -  
Pad8 Gpiob[2] Spi0_miso(io) Spi1_miso(io) I2c_scl(io) Uart0_tx LpUart_tx（o） - - -  
Pad9 Gpiob[3] Spi0_mosi(io) Spi1_mosi(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -  
Pad10 Gpiob[4] Spi0_sck(io) Spi1_sck(io) I2c_scl(i) Uart0_tx LpUart_tx - - -  
Pad11 Gpiob[5] Spi0_nss(io) Spi1_nss(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i)   -  
Pad12 Gpioc[0] Spi0_miso(io) Spi1_miso(io) I2c_scl(i) Uart0_tx LpUart_tx（o） - - -  
Pad13 Gpioc[1] Spi0_mosi(io) Spi1_mosi(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -  
Pad14 Gpioc[2] Spi0_sck(io) Spi1_sck(io) I2c_scl(i) Uart0_tx（o） LpUart_tx（o） - - -  
Pad15 Gpioc[3] Spi0_nss(io) Spi1_nss(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -

### PDF page 146

DESKTOP-0N2VR55
2025-12-29 14:39:27 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 145 / 146 页 
 
寄 存
器 
复用function（RISCV版本） 复用bist 复用
sdebug 
pin 0 1 2 3 4 5 6 7   
Pad0 jtag_tdi I2c_scl (i)） Uart0_tx （o） LpUart_tx
（o） 
Rtc_1hz_clk
（o） 
F_D（频率检测）(i) Gpioa[0] Trng_Ro_clk0 Bistda sdebug_sd
a 
Pad1  I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - F_D（频率检测）(i) Gpioa[1] Trng_Ro_clk1 Bisttck sdebug_scl 
Pad2 Gpioa[2] OneWire io) PG TH TL VH VL Trng_Ro_clk2 -  
Pad3 jtag_tms F_D（频率检测）
(i) 
Rtc_1hz_clk
（o） 
- Gpioa[3] Trng_Ro_o
ut0 
Trng_
Ro_ou
t1 
Trng_Ro_
out2 
-  
Pad4 Swdio I2c_scl(i) Uart0_tx（o） LpUart_tx(o) Rtc_1hz_clk
（o） 
- Gpioa[4] Trng_Ro_clk3 -  
Pad5 swclk I2c_sda(io) Uart0_rx(i) LpUart_rx(i) Rtc_1hz_clk
（o） 
- Gpioa[5] Trng_Ro_
out3 
-  
Pad6 jtag_tdo LpUart_tx（o） I2c_scl(i) Uart0_tx F_D(i) Gpiob[0] - - -  
Pad7 Gpiob[1] LpUart_rx(i) I2c_sda(io) Uart0_rx(i) F_D(i) - - - -  
Pad8 Gpiob[2] Spi0_miso(io) Spi1_miso(io) I2c_scl(io) Uart0_tx LpUart_tx（o） - - -  
Pad9 Gpiob[3] Spi0_mosi(io) Spi1_mosi(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -  
Pad10 Gpiob[4] Spi0_sck(io) Spi1_sck(io) I2c_scl(i) Uart0_tx LpUart_tx - - -  
Pad11 Gpiob[5] Spi0_nss(io) Spi1_nss(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i)   -  
Pad12 Gpioc[0] Spi0_miso(io) Spi1_miso(io) I2c_scl(i) Uart0_tx LpUart_tx（o） - - -  
Pad13 Gpioc[1] Spi0_mosi(io) Spi1_mosi(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -  
Pad14 Gpioc[2] Spi0_sck(io) Spi1_sck(io) I2c_scl(i) Uart0_tx（o） LpUart_tx（o） - - -  
Pad15 Gpioc[3] Spi0_nss(io) Spi1_nss(io) I2c_sda(io) Uart0_rx(i) LpUart_rx(i) - - -  
 
注意：如果一个IP同时复用在多个pad上，pad编号小的复用优先级高。”-”表
示无效复用，状态未知。 
 
产品需求：8脚封装：VDDH\GND\ OneWire\UART\I2C 复用 
   20 脚封装：OneWire\2路UART\I2C\２路SPI 
 
6.3 IO 寄存器表 
7、 模拟模块 
8、 DEBUG模式

## CLK_DIV0

### PDF page 128

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 127 / 146 页 
最大频率公式为：系统时钟/12。CLK_DIV0最小值为10， 即 CLK_DIV0 大于等于10。 
4.20.6 SPI_MODE 
Offset:0x40 
The SPI master or slave can be selected by write this register. 
Field Name Default Access Description 
31: 1  0x0 RO Reserved. 
0 MS_MODE 0x1 R/W 0x0: SPI slave mode. 
0x1: SPI master mode. 
 
4.20.7 SPI_CTRL 
Offset:0x44 
User can control phase, polarity and data length by this control register. 
Field Name Default Access Description 
31: 9  0x0 RO Reserved. 
8 NSS_TOGGLE 0x0 R/W 0x0: the NSS toggle at end of each data item. 
0x0: the NSS is not change until the SPI master stop. 
7 CPOL 0x0 R/W Clock polarity 
0x0: Inactive state of serial clock is low. 
0x1: Inactive state of serial clock is high. 
6 CPHA 0x0 R/W Clock phase 
0x0: Serial clock toggles in middle of first data bit. 
0x1: Serial clock toggles at start of first data bit. 
5: 4 TMOD 0x0 R/W 0x0: Transmit & Receive. 
0x1: Transmit Only. 
0x2: Receive Only. 
0x3: Transmit & Receive. disabled 
3: 0 DATA_SIZE 0x7 R/W Data frame size. 
 DATA_SIZE 
DATA_SIZE value Description 
0x0 Reserved. If user set this value, it will be replaced by the default value 0x7. 
0x1 Reserved. If user set this value, it will be replaced by the default value 0x7. 
0x2 Reserved. If user set this value, it will be replaced by the default value 0x7. 
0x3 4-bit data length for each transfer. 
0x4 5-bit data length for each transfer. 
0x5 6-bit data length for each transfer. 
0x6 7-bit data length for each transfer. 
0x7 8-bit data length for each transfer. 
0x8 9-bit data length for each transfer.

## PERI_CLKEN

### PDF page 22

DESKTOP-0N2VR55
2025-12-29 14:39:00 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 21 / 146 页 
… 
1: 2 div 
0: 1 div 
[1:0] pclk_div RW  2'b0 
3: 8 div 
2: 4 div 
1: 2 div 
0: 1 div 
0x004 SYSCTL_CR1 [31:2]  Reserved RO  30'b0 
 
[1:0] clk_lpuart_sel RW  2’b0 
3: apb clock 
2: apb clock 
0: OSC32K 
0x008 OSC_CR [31:3]  Reserved RO  29'b0   
[2:0] osc_trim_sel RW  3’b0 
4 :60M 
3 48M 
2 32M 
1: 24M 
0: 16M 
0x00C PERI_CLKEN 
[31:2
9] 
reserved RO  3’b0  
[28] cj_efuse_hclken RW 1’b0 
1: cj_efuse clk enable 
0: cj_efuse clk disable 
[27] cj_dec_hclken 
 
RW 
1’b0 
1: cj_dec clk enable 
0: cj_dec clk disable 
[26] cj_enc_hclken RW  1’B0 
1: cj_enc clk enable 
0: cj_enc clk disable 
[25] puf _hclken RW  1’b0 
1: puf clk enable 
0: puf clk disable 
[24] ske _hclken RW  1’b0 
1: ske clk enable 
0: ske clk disable 
[23] pke _hclken RW  1’b0 
1: pke clk enable 
0: pke clk disable 
[22] hash _hclken RW  1’b0 
1: hash clk enable 
0: hash clk disable 
[21] trng _hclken RW  1’b0 
1: trng clk enable 
0: trng clk disable 
[20] crc_hclken RW  1‘b0 
1: crc clock enable 
0: crc clock disable 
[19] flsc_hclken RW  1‘b0 
1: flash ctrl clock enable 
0: flash ctrl clock disable 
[18] reserved RO  1’b0

### PDF page 134

DESKTOP-0N2VR55
2025-12-29 14:39:24 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 133 / 146 页 
如果寄存器BAUD小于16，那么波特率最小分频为16；如果BAUD=17，那么波
特率分频为17，表示tx发送一拍数据或者rx接收一拍数据需要17拍uart驱动
时钟周期。 
LPUART介绍： 
低功耗LPUART与正常的UART使用起来没区别，编程接口一致。设计LPUART
的思路是在APB总线接口与UART模块连接之间插入PCLK到LPCLK时钟域的时
序转换，因此配置LPUART会需要5拍LPCLK周期时间，会比较慢，用于同步。
软件编程无需等待，此过程由硬件握手保证正确。 
LPUART使用步骤： 
1， 配置SYSCTRL.SYSCTL1，选择LPUART驱动时钟，前提是RCL或者 已经可以使用 
2， 配置SYSCTRL.peri_clken，开启LPUART时钟 
3， 配置LPUART编程接口（此步比正常UART配置过程慢5拍左右LPCLK周期） 
 
Project Name CY63300 
BASE ADDR 
 
Offset RegName Bit FieldName RW  ResetValue Description 
0x000 TX_RX_BUF [31:8]  Reserved RO  24'h0 
 
[7:0] Tx_rx_buf RW  8’b0 
Tx data buf, write only; 
Rx data buf, read only 
0x004 STAT [31:4]  reserved RO  28‘h0 
 
[3]  Rx_buf_overrun RW  1’b0 Rx buf overrun, write 1 to clear 
[2] Tx_buf_overrun RW  1’b0 Tx buf overrun, write 1 to clear 
[1] Rx_buf_full RO  1’b0 Rx buf full 
[0] Tx_buf_full RO  1’b0 Tx buf full 
0x008 CTRL [31:6]  Reserved RO  26'b0  Reserved 
[5] Rx_overrun_int_en RW  1’b0 Rx overrun interrupt enable 
[4] Tx_overrun_int_en RW  1’b0 Tx overrun interrupt enable 
[3] Rx_int_en RW  1’b0 Rx interrupt enable 
[2] Tx_int_en RW  1’b0 Tx interrupt enable  
[1] Rx_en RW  1’b0 Rx enable 
[0] Tx_en RW  1’b0 Tx enable 
0x00C INT_STAT [31:4]  Reserved RO  28'b0 Reserved 
[3] Rx_overrun_int RW  1’b0 Rx overrun interrupt stat, write clear 
[2] Tx_overrun_int RW  1’b0 Tx overrun interrupt stat, write clear 
[1] Rx_int RW  1’b0 Rx interrupt, write clear 
[0] Tx_int RW  1’b0 Tx interrupt, write clear 
0x010 BAUD [31:20]  Reserved RO  12’b0  Reserved 
[19:0] bauddiv RW  20’b0 Baud divider 
注意：在低速时钟下清中断会比较慢，请在中断服务程序内读中断STAT状态，确保中断清掉
后再退出中断服务程序。

## PADMUX

No extracted-text match.

## I2CM_CTRL

## PERI_RST

## FIFO

### PDF page 126

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 125 / 146 页 
Field Name Default Access Description 
interrupt of the RAW_INTR_STA register. 
5 RX_THOLD_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_THOLD 
interrupt of the RAW_INTR_STA register. 
4 TX_WERR_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_WERR 
interrupt of the RAW_INTR_STA register. 
3 TX_RERR_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_RERR 
interrupt of the RAW_INTR_STA register. 
2 TX_FULL_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_FULL 
interrupt of the RAW_INTR_STA register. 
1 TX_EMPTY_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_EMPTY 
interrupt of the RAW_INTR_STA register. 
0 TX_THOLD_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_THOLD 
interrupt of the RAW_INTR_STA register. 
 
4.20 SPI（SPI0,SPI1） 
4.20.1 MODULE_CTRL 
Offset:0x0 
All of sub modules (TX FIFO, RX FIFO, SPI) are controlled by this register. 
Field Name Default Access Description 
31: 4  0x0 RO Reserved. 
3 RX_FIFO_EN 0x0 R/W RX FIFO enable controller. 
0x0: disable RX FIFO. 
0x1: enable RX FIFO. 
2 TX_FIFO_EN 0x0 R/W TX FIFO enable controller. 
0x0: disable TX FIFO. 
0x1: enable TX FIFO. 
1 RESERVED 0x1 RO  
0 SPI_EN 0x0 R/W 0x0: disable SPI module. 
0x1: enable SPI module. 
 
4.20.2 TX_FIFO 
Offset:0x8 
The TX data is stored in this FIFO, then the SPI will read from this FIFO, and send the data. 
Field Name Default  Access Description 
31: 16  0x0 RO Reserved. 
15: 0 TX_DATA  WO Transmitting data

### PDF page 129

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 128 / 146 页 
0x9 10-bit data length for each transfer. 
0xA 11-bit data length for each transfer. 
0xB 12-bit data length for each transfer. 
0xC 13-bit data length for each transfer. 
0xD 14-bit data length for each transfer. 
0xE 15-bit data length for each transfer. 
0xF 16-bit data length for each transfer. 
 
4.20.8 SPI_STA 
Offset:0x48 
The SPI working status can be found in this register. 
Field Name Default Access Description 
31: 1  0x0 RO Reserved. 
0 SPI_WORKING 0x0 RO SPI master or slave is working. 
 
4.20.9 INTR_CTRL 
Offset:0x4c 
This register controls the threshold value for the transmit and receive FIFO memory. 
Field Name Default Access Description 
31: 17  0x0 RO Reserved. 
16 TH_MODE 0x0 R/W 0x1: not less than threshold. 
0x0: not larger than threshold. 
15: 10  0x0 RO Reserved. 
9: 8 RX_FIFO_TH 0x1 R/W RX FIFO threshold level control bits. If the received 
data in RX FIFO equal the threshold value, an interrupt 
will be generated. 
0x1: 4-byte data 
0x2: 8-byte data 
0x3: 12-byte data 
7: 2  0x0 RO Reserved. 
1: 0 TX_FIFO_TH 0x1 R/W TX FIFO threshold control bits. 
0x1: 4-byte 
0x2: 8-byte 
0x3: 12-byte 
 
4.20.10 INTR_EN 
Offset:0x50

### PDF page 131

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 130 / 146 页 
Offset:0x58 
The raw of interrupts status register. 
Field Name Default Access Description 
31: 18  0x0 RO Reserved. 
17 RAW_SPI_STOP 0x0 RO SPI master: if the TX FIFO is empty, or the RX 
FIFO is full the interrupt will be generated 
before the FSM enter the SPIM_IDLE state. 
SPI slave: the interrupt will be generated after 
one data transfer. 
16:10  0x0 RO  
9 RAW_RX_WERR 0x0 RO The interrupt will be generated, when the RX 
FIFO is written after the RX FIFO is full. 
8 RAW_RX_RERR 0x0 RO The interrupt will be generated, when the RX 
FIFO is read after the RX FIFO is empty. 
7 RAW_RX_FULL 0x0 RO The interrupt will be generated when RX FIFO is 
full. 
6 RAW_RX_EMPTY 0x0 RO The interrupt will be generated when RX FIFO is 
empty. 
5 RAW_RX_THOLD 0x0 RO TH_MODE = 0 (TH_MODE is field of 
INTR_CTRL register) 
The interrupt will be generated, when the RX 
FIFO depth of data not larger than threshold 
value of RX_FIFO_TH (the field in 
INTR_CTRL register).  
TH_MODE = 1 
The interrupt will be generated, when the RX 
FIFO depth of data not less than threshold value 
of RX_FIFO_TH. 
4 RAW_TX_WERR 0x0 RO The interrupt will be generated, when the TX 
FIFO is written after the TX FIFO is full. 
3 RAW_TX_RERR 0x0 RO The interrupt will be generated, when the TX 
FIFO is read after the TX FIFO is empty. 
2 RAW_TX_FULL 0x0 RO The interrupt will be generated when TX FIFO is 
full. 
1 RAW_TX_EMPTY 0x0 RO The interrupt will be generated when TX FIFO is 
empty. 
0 RAW_TX_THOLD 0x0 RO TH_MODE = 0 
The interrupt will be generated, when the TX 
FIFO depth of data not larger than threshold 
value of TX_FIFO_TH (the field in

### PDF page 132

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 131 / 146 页 
Field Name Default Access Description 
INTR_CTRL register). 
TH_MODE = 1 
The interrupt will be generated, when the TX 
FIFO depth of data not less than threshold value 
of TX_FIFO_TH. 
 
4.20.13 INTR_UNMASK 
Offset:0x5c 
the interrupt can be masked by this control register. 
Field Name Default Access Description 
31: 18  0x0 RO Reserved. 
17 SPI_STOP_MASK 0x0 R/W Interrupt unmask register 
0x0: masked 
0x1: unmasked. 
16:10  0x0 RO Reserved. 
9 RX_WERR_MASK 0x0 R/W Interrupt unmask register 
0x0: masked 
0x1: unmasked. 
8 RX_RERR_MASK 0x0 R/W 
7 RX_FULL_MASK 0x0 R/W 
6 RX_EMPTY_MASK 0x0 R/W 
5 RX_THOLD_MASK 0x0 R/W 
4 TX_WERR_MASK 0x0 R/W 
3 TX_RERR_MASK 0x0 R/W 
2 TX_FULL_MASK 0x0 R/W 
1 TX_EMPTY_MASK 0x0 R/W 
0 TX_THOLD_MASK 0x0 R/W 
 
4.20.14 INTR_CLR 
Offset:0x60 
the control register be use to clear interrupt. 
Field Name Default Access Description 
31: 18  0x0 RO Reserved. 
17 SPI_STOP_CLR 0x0 WO Write 1’b1 to clear the RAW_SPI_STOP 
interrupt of the RAW_INTR_STA register. 
16:10   RO Reserved. 
9 RX_WERR_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_WERR 
interrupt of the RAW_INTR_STA register. 
8 RX_RERR_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_RERR

### PDF page 133

DESKTOP-0N2VR55
2025-12-29 14:39:23 shawlo&刘天翔
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷内部文件
杭州旗捷科技股份有限公司 
Hangzhou Chipjet Technology Co.,Ltd 
HZQJ-YF-PC-002-04-01  版本：A0 
文件只限在杭州旗捷科技股份有限公司内部使用，未经公司许可不得擅自出版、复印。 
第 132 / 146 页 
Field Name Default Access Description 
interrupt of the RAW_INTR_STA register. 
7 RX_FULL_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_FULL 
interrupt of the RAW_INTR_STA register. 
6 RX_EMPTY_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_EMPTY 
interrupt of the RAW_INTR_STA register. 
5 RX_THOLD_CLR 0x0 WO Write 1’b1 to clear the RAW_RX_THOLD 
interrupt of the RAW_INTR_STA register. 
4 TX_WERR_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_WERR 
interrupt of the RAW_INTR_STA register. 
3 TX_RERR_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_RERR 
interrupt of the RAW_INTR_STA register. 
2 TX_FULL_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_FULL 
interrupt of the RAW_INTR_STA register. 
1 TX_EMPTY_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_EMPTY 
interrupt of the RAW_INTR_STA register. 
0 TX_THOLD_CLR 0x0 WO Write 1’b1 to clear the RAW_TX_THOLD 
interrupt of the RAW_INTR_STA register. 
4.20.15 DMA_CTRL 
Offset:0x64 
the control register be use to clear interrupt. 
Field Name Default Access Description 
31: 2  0x0 RO Reserved. 
1 rx_dma_en 0x0 RW 接收数据dma请求使能 
0 tx_dma_en 0x0 RW 发送数据dma请求使能 
4.20.16 DMA_TH 
Offset:0x68 
the control register be use to clear interrupt. 
Field Name Default Access Description 
31:2  0x0 RO Reserved. 
12:8 rx_dma_th 0x8 RW 当rx fifo中的数据个数大于rx_dma_th时，spi
拉起rx_req 
7:5  0x0 RO Reserved. 
4:0 tx_dma_th 0x8 RW 当tx fifo中的数据个数小于rx_dma_th时，spi
拉起tx_req 
 
4.21 UART
