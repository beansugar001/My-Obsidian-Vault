`timescale 1ns/1ps
`define CAP 8
`define POL 3
`define HAT_ENTRIES 256
`define HAT_BLOCK_SIZE 16
`define HAT_POOL_SHIFT 4
`define HAT_ALLOC_MODE 3
`define HAT_PARALLEL_WIDTH 16
`define HAT_MATCH_MODE 1
`define HAT_MATCH_WIDTH 16
`include "D:/CY_SIM/P11/U/src/rtl/bnbcache.v"
`include "D:/CY_SIM/P11/U/src/rtl/clint.v"
`include "D:/CY_SIM/P11/U/src/rtl/combined.v"
`include "D:/CY_SIM/P11/U/src/rtl/csr_reg.v"
`include "D:/CY_SIM/P11/U/src/rtl/ctrl.v"
`include "D:/CY_SIM/P11/U/src/rtl/div.v"
`include "D:/CY_SIM/P11/U/src/rtl/ex.v"
`include "D:/CY_SIM/P11/U/src/rtl/fnld.v"
`include "D:/CY_SIM/P11/U/src/rtl/fnst.v"
`include "D:/CY_SIM/P11/U/src/rtl/gen_dff.v"
`include "D:/CY_SIM/P11/U/src/rtl/hat_core_param.v"
`include "D:/CY_SIM/P11/U/src/rtl/id.v"
`include "D:/CY_SIM/P11/U/src/rtl/id_ex.v"
`include "D:/CY_SIM/P11/U/src/rtl/if_id.v"
`include "D:/CY_SIM/P11/U/src/rtl/ldptr.v"
`include "D:/CY_SIM/P11/U/src/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/P11/U/src/rtl/mcu_security_system.v"
`include "D:/CY_SIM/P11/U/src/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/P11/U/src/rtl/metacache_t4.v"
`include "D:/CY_SIM/P11/U/src/rtl/pc_reg.v"
`include "D:/CY_SIM/P11/U/src/rtl/ram.v"
`include "D:/CY_SIM/P11/U/src/rtl/regs.v"
`include "D:/CY_SIM/P11/U/src/rtl/rib.v"
`include "D:/CY_SIM/P11/U/src/rtl/seu.v"
`include "D:/CY_SIM/P11/U/src/rtl/tcu.v"
`include "D:/CY_SIM/P11/U/src/rtl/tinyriscv.v"
`include "D:/CY_SIM/P11/U/src/top.v"
