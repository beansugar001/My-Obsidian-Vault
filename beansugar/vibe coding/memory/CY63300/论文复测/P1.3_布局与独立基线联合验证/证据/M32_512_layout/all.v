`timescale 1ns/1ps
`define CAP 8
`define POL 3
`define HAT_ENTRIES 512
`define HAT_BLOCK_SIZE 16
`define HAT_POOL_SHIFT 4
`define HAT_ALLOC_MODE 1
`define HAT_PARALLEL_WIDTH 32
`define HAT_MATCH_MODE 1
`define HAT_MATCH_WIDTH 32
`include "D:/CY_SIM/P13/src/rtl/bnbcache.v"
`include "D:/CY_SIM/P13/src/rtl/clint.v"
`include "D:/CY_SIM/P13/src/rtl/combined.v"
`include "D:/CY_SIM/P13/src/rtl/csr_reg.v"
`include "D:/CY_SIM/P13/src/rtl/ctrl.v"
`include "D:/CY_SIM/P13/src/rtl/div.v"
`include "D:/CY_SIM/P13/src/rtl/ex.v"
`include "D:/CY_SIM/P13/src/rtl/fnld.v"
`include "D:/CY_SIM/P13/src/rtl/fnst.v"
`include "D:/CY_SIM/P13/src/rtl/gen_dff.v"
`include "D:/CY_SIM/P13/src/rtl/hat_core_param.v"
`include "D:/CY_SIM/P13/src/rtl/id.v"
`include "D:/CY_SIM/P13/src/rtl/id_ex.v"
`include "D:/CY_SIM/P13/src/rtl/if_id.v"
`include "D:/CY_SIM/P13/src/rtl/ldptr.v"
`include "D:/CY_SIM/P13/src/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/P13/src/rtl/mcu_security_system.v"
`include "D:/CY_SIM/P13/src/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/P13/src/rtl/metacache_t4.v"
`include "D:/CY_SIM/P13/src/rtl/pc_reg.v"
`include "D:/CY_SIM/P13/src/rtl/ram.v"
`include "D:/CY_SIM/P13/src/rtl/regs.v"
`include "D:/CY_SIM/P13/src/rtl/rib.v"
`include "D:/CY_SIM/P13/src/rtl/seu.v"
`include "D:/CY_SIM/P13/src/rtl/tcu.v"
`include "D:/CY_SIM/P13/src/rtl/tinyriscv.v"
`include "D:/CY_SIM/P13/src/top.v"
