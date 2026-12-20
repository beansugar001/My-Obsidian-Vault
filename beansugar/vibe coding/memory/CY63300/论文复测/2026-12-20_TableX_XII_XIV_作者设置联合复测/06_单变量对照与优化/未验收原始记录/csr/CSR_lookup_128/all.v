`timescale 1ns/1ps
`define CAP 8
`define POL 4
`define HAT_ENTRIES 128
`define HAT_BLOCK_SIZE 16
`define HAT_POOL_SHIFT 4
`define HAT_ALLOC_MODE 1
`define HAT_PARALLEL_WIDTH 4
`define HAT_MATCH_MODE 1
`define HAT_MATCH_WIDTH 4
`include "D:/CY_SIM/N1220/csr/counter12/rtl/bnbcache.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/clint.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/combined.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/csr_reg.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/ctrl.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/div.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/ex.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/fnld.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/fnst.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/gen_dff.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/hat_core_param.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/id.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/id_ex.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/if_id.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/ldptr.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/mcu_memory_security.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/mcu_security_system.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/memory_security_instruction_handler.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/metacache_t4.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/pc_reg.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/ram.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/regs.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/rib.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/seu.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/tcu.v"
`include "D:/CY_SIM/N1220/csr/counter12/rtl/tinyriscv.v"
`include "D:/CY_SIM/N1220/csr/counter12/top.v"
