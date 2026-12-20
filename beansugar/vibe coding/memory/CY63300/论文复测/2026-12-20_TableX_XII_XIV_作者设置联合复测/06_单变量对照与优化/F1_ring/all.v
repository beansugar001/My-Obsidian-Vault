`timescale 1ns/1ps
`define CAP 8
`define POL 4
`define HAT_ENTRIES 256
`define HAT_BLOCK_SIZE 16
`define HAT_POOL_SHIFT 4
`define HAT_ALLOC_MODE 1
`define HAT_PARALLEL_WIDTH 4
`define HAT_MATCH_MODE 1
`define HAT_MATCH_WIDTH 4
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/bnbcache.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/clint.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/combined.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/csr_reg.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/ctrl.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/div.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/ex.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/fnld.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/fnst.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/gen_dff.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/hat_core_param.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/id.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/id_ex.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/if_id.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/ldptr.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/mcu_security_system.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/metacache_t4.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/pc_reg.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/ram.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/regs.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/rib.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/seu.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/tcu.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/rtl/tinyriscv.v"
`include "D:/CY_SIM/N1220/variants/fifo_on/top.v"
