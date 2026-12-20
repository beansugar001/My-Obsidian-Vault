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
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/bnbcache.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/clint.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/combined.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/csr_reg.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/ctrl.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/div.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/ex.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/fnld.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/fnst.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/gen_dff.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/hat_core_param.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/id.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/id_ex.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/if_id.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/ldptr.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/mcu_security_system.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/metacache_t4.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/pc_reg.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/ram.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/regs.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/rib.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/seu.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/tcu.v"
`include "D:/CY_SIM/N1220/csr/counter_src/rtl/tinyriscv.v"
`include "D:/CY_SIM/N1220/csr/counter_src/top.v"
