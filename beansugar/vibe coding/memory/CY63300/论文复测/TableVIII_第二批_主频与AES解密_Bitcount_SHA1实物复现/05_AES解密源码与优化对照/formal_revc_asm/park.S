.section .park, "ax"
.option norvc
.option norelax
.globl park_entry, park
park_entry:
    jal ra, park
park:
    j .
    j .
    j .
