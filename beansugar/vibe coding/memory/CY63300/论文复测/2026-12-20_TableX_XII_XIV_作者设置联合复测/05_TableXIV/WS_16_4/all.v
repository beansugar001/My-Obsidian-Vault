`timescale 1ns/1ps
`define LONG_N 1000000
`define CAP 16
`define POL 4
`define HAT_ENTRIES 256
`define HAT_BLOCK_SIZE 32
`define HAT_POOL_SHIFT 5
`define HAT_ALLOC_MODE 1
`define HAT_PARALLEL_WIDTH 4
`define HAT_MATCH_MODE 1
`define HAT_MATCH_WIDTH 4
`include "D:/CY_SIM/N1220/src/rtl/bnbcache.v"
`include "D:/CY_SIM/N1220/src/rtl/clint.v"
`include "D:/CY_SIM/N1220/src/rtl/combined.v"
`include "D:/CY_SIM/N1220/src/rtl/csr_reg.v"
`include "D:/CY_SIM/N1220/src/rtl/ctrl.v"
`include "D:/CY_SIM/N1220/src/rtl/div.v"
`include "D:/CY_SIM/N1220/src/rtl/ex.v"
`include "D:/CY_SIM/N1220/src/rtl/fnld.v"
`include "D:/CY_SIM/N1220/src/rtl/fnst.v"
`include "D:/CY_SIM/N1220/src/rtl/gen_dff.v"
`include "D:/CY_SIM/N1220/src/rtl/hat_core_param.v"
`include "D:/CY_SIM/N1220/src/rtl/id.v"
`include "D:/CY_SIM/N1220/src/rtl/id_ex.v"
`include "D:/CY_SIM/N1220/src/rtl/if_id.v"
`include "D:/CY_SIM/N1220/src/rtl/ldptr.v"
`include "D:/CY_SIM/N1220/src/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/N1220/src/rtl/mcu_security_system.v"
`include "D:/CY_SIM/N1220/src/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/N1220/src/rtl/metacache_t4.v"
`include "D:/CY_SIM/N1220/src/rtl/pc_reg.v"
`include "D:/CY_SIM/N1220/src/rtl/ram.v"
`include "D:/CY_SIM/N1220/src/rtl/regs.v"
`include "D:/CY_SIM/N1220/src/rtl/rib.v"
`include "D:/CY_SIM/N1220/src/rtl/seu.v"
`include "D:/CY_SIM/N1220/src/rtl/tcu.v"
`include "D:/CY_SIM/N1220/src/rtl/tinyriscv.v"
`include "top.v"
