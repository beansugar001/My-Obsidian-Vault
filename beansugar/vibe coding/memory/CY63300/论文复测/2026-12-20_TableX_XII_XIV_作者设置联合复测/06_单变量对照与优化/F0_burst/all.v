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
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/bnbcache.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/clint.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/combined.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/csr_reg.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/ctrl.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/div.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/ex.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/fnld.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/fnst.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/gen_dff.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/hat_core_param.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/id.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/id_ex.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/if_id.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/ldptr.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/mcu_security_system.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/metacache_t4.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/pc_reg.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/ram.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/regs.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/rib.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/seu.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/tcu.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/rtl/tinyriscv.v"
`include "D:/CY_SIM/N1220/variants/fifo_off/top.v"
