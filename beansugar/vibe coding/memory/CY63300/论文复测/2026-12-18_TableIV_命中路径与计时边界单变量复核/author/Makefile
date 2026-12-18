CROSS ?= riscv32-unknown-elf-
CC := $(CROSS)gcc
OBJDUMP := $(CROSS)objdump
SIZE := $(CROSS)size
CFLAGS ?= -O2 -march=rv32im -mabi=ilp32 -mcmodel=medlow -mstrict-align -ffreestanding -fno-builtin -ffunction-sections -fdata-sections
LDFLAGS ?= -nostartfiles -nostdlib -Wl,--gc-sections -T platform/generic/link.ld
COMMON := common/platform_stub.c common/trap_record.c platform/generic/platform_trap.c platform/generic/crt0.S platform/generic/trap_entry.S
PROGRAMS := microbench/instruction_latency firmware_case/sensor_control stress/metacache_workset stress/hat_exhaustion stress/quarantine_saturation stress/adversarial_alloc stress/wcet_isr

.PHONY: all clean list
all: $(addsuffix .elf,$(PROGRAMS))
list:
	@printf '%s\n' $(PROGRAMS)
%.elf: %.c $(COMMON)
	$(CC) $(CFLAGS) $(CPPFLAGS) $^ $(LDFLAGS) -o $@
	$(SIZE) $@
	$(OBJDUMP) -d $@ > $@.dis
clean:
	rm -f $(addsuffix .elf,$(PROGRAMS)) $(addsuffix .elf.dis,$(PROGRAMS))
