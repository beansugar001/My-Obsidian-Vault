
`define CpuResetAddr 32'h0

`define RstEnable 1'b0
`define RstDisable 1'b1
`define ZeroWord 32'h0
`define ZeroReg 5'h0
`define WriteEnable 1'b1
`define WriteDisable 1'b0
`define ReadEnable 1'b1
`define ReadDisable 1'b0
`define True 1'b1
`define False 1'b0
`define ChipEnable 1'b1
`define ChipDisable 1'b0
`define JumpEnable 1'b1
`define JumpDisable 1'b0
`define DivResultNotReady 1'b0
`define DivResultReady 1'b1
`define DivStart 1'b1
`define DivStop 1'b0
`define HoldEnable 1'b1
`define HoldDisable 1'b0
`define Stop 1'b1
`define NoStop 1'b0
`define RIB_ACK 1'b1
`define RIB_NACK 1'b0
`define RIB_REQ 1'b1
`define RIB_NREQ 1'b0
`define INT_ASSERT 1'b1
`define INT_DEASSERT 1'b0

`define INT_BUS 7:0
`define INT_NONE 8'h0
`define INT_RET 8'hff
`define INT_TIMER0 8'b00000001
`define INT_TIMER0_ENTRY_ADDR 32'h4

`define Hold_Flag_Bus   2:0
`define Hold_None 3'b000
`define Hold_Pc   3'b001
`define Hold_If   3'b010
`define Hold_Id   3'b011


`define INST_TYPE_I 7'b0010011
`define INST_ADDI   3'b000
`define INST_SLTI   3'b010
`define INST_SLTIU  3'b011
`define INST_XORI   3'b100
`define INST_ORI    3'b110
`define INST_ANDI   3'b111
`define INST_SLLI   3'b001
`define INST_SRI    3'b101


`define INST_TYPE_L 7'b0000011
`define INST_LB     3'b000
`define INST_LH     3'b001
`define INST_LW     3'b010
`define INST_LBU    3'b100
`define INST_LHU    3'b101


`define INST_TYPE_S 7'b0100011
`define INST_SB     3'b000
`define INST_SH     3'b001
`define INST_SW     3'b010


`define INST_TYPE_R_M 7'b0110011

`define INST_ADD_SUB 3'b000
`define INST_SLL    3'b001
`define INST_SLT    3'b010
`define INST_SLTU   3'b011
`define INST_XOR    3'b100
`define INST_SR     3'b101
`define INST_OR     3'b110
`define INST_AND    3'b111

`define INST_MUL    3'b000
`define INST_MULH   3'b001
`define INST_MULHSU 3'b010
`define INST_MULHU  3'b011
`define INST_DIV    3'b100
`define INST_DIVU   3'b101
`define INST_REM    3'b110
`define INST_REMU   3'b111


`define INST_JAL    7'b1101111
`define INST_JALR   7'b1100111

`define INST_LUI    7'b0110111
`define INST_AUIPC  7'b0010111
`define INST_NOP    32'h00000001
`define INST_NOP_OP 7'b0000001
`define INST_MRET   32'h30200073
`define INST_RET    32'h00008067

`define INST_FENCE  7'b0001111
`define INST_ECALL  32'h73
`define INST_EBREAK 32'h00100073


`define INST_TYPE_B 7'b1100011
`define INST_BEQ    3'b000
`define INST_BNE    3'b001
`define INST_BLT    3'b100
`define INST_BGE    3'b101
`define INST_BLTU   3'b110
`define INST_BGEU   3'b111


`define INST_CSR    7'b1110011
`define INST_CSRRW  3'b001
`define INST_CSRRS  3'b010
`define INST_CSRRC  3'b011
`define INST_CSRRWI 3'b101
`define INST_CSRRSI 3'b110
`define INST_CSRRCI 3'b111


`define CSR_CYCLE   12'hc00
`define CSR_CYCLEH  12'hc80
`define CSR_MTVEC   12'h305
`define CSR_MCAUSE  12'h342
`define CSR_MEPC    12'h341
`define CSR_MIE     12'h304
`define CSR_MSTATUS 12'h300
`define CSR_MSCRATCH 12'h340

`define RomNum 4096

`define MemNum 4096
`define MemBus 31:0
`define MemAddrBus 31:0

`define InstBus 31:0
`define InstAddrBus 31:0


`define RegAddrBus 4:0
`define RegBus 31:0
`define DoubleRegBus 63:0
`define RegWidth 32
`define RegNum 32
`define RegNumLog2 5


`define TagEnable 1'b1
`define TagDisable 1'b0


`define ExtTagBus 3:0
`define PTR_TAG_BIT 3
`define SEC_LEVEL_HI 2
`define SEC_LEVEL_LO 1
`define TRUST_TAG_BIT 0


`define SEC_LEVEL_BUS 1:0
`define SEC_LEVEL_LOW 2'b00
`define SEC_LEVEL_MID 2'b01
`define SEC_LEVEL_HIGH 2'b10
`define SEC_LEVEL_TOP 2'b11


`define TrustEnable 1'b1
`define TrustDisable 1'b0


`define INST_SETSL   7'b1010101
`define INST_SETRUST 7'b1011101


`define PLM_BASE_ADDR      32'h7000_0000
`define PLM_SIZE           32'h00002000


`define PLM_POINTER_SIZE   8
`define PLM_MAX_POINTERS   1024
`define PLM_PTR_MASK       32'h000003FF


`define PLM_BASE_OFFSET(id)  (((id) & `PLM_PTR_MASK) << 3)
`define PLM_BOUND_OFFSET(id) (((id) & `PLM_PTR_MASK) << 3) + 4


`define CSR_PLBR      12'h800
`define CSR_BNBSP     12'h801
`define BNB_STACK_BASE      32'hFFFF_FF00


`define CSR_SAFETY_CTRL 12'h803
`define SAFETY_CHECK_ENABLE_BIT 0
`define SAFETY_LOCK_BIT         1


`define INST_WRTAG   7'b1011011
`define INST_WRSPREG 7'b1011111
`define INST_RDSPREG 7'b1000111
`define INST_WRPLM   7'b1111011
`define INST_LDBNB   7'b1101011
`define INST_LDPTR   7'b1001111
`define INST_FNST    7'b1010011
`define INST_FNLD    7'b1010111


`define EXC_MEMORY_VIOLATION 32'h5

`define HAT_ENTRY_WIDTH 58
`ifndef HAT_ENTRIES
`define HAT_ENTRIES 8
`endif
`define HAT_INDEX_WIDTH 8
`define ADDR_WIDTH 32
`define DATA_WIDTH 32
`define TAG_WIDTH 4
`define SIZE_WIDTH 16


`define MEM_FREE       2'b00
`define MEM_ALLOC      2'b01
`define MEM_FREED      2'b10
`define MEM_QUARANTINE 2'b11


`define MEM_RELEASED   2'b10


`define OP_HALLOC      3'b001
`define OP_HFREE       3'b010
`define OP_STACK_CHECK 3'b100
`define OP_VALIDATE_PTR 3'b101


`define ERR_NONE              4'b0000
`define ERR_INVALID_OP        4'b0001
`define ERR_HAT_FULL          4'b0010
`define ERR_POOL_EXHAUSTED    4'b0011
`define ERR_CHECKSUM          4'b0100
`define ERR_ADDR_NOT_FOUND    4'b0101
`define ERR_STACK_OVERFLOW    4'b0110
`define ERR_MISALIGNED        4'b0111
`define ERR_DOUBLE_FREE       4'b1000
`define ERR_USE_AFTER_FREE    4'b1001
`define ERR_INVALID_PTR       4'b1010
`define ERR_MAGIC_MISMATCH    4'b1011
`define ERR_GEN_MISMATCH      4'b1100
`define ERR_RO_WRITE          4'b1101


`define PTR_MAGIC       8'hA5
`define PTR_FREED_MAGIC 8'hDE


`define QUARANTINE_DEPTH 4'd8
`define DF_CACHE_DEPTH   3'd4


`define GEN_WIDTH 16
