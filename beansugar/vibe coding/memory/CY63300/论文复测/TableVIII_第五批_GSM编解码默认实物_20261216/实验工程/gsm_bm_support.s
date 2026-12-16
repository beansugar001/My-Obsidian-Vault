	.file	"gsm_bm_support.c"
	.option nopic
	.text
	.section	.text.gsm_bm_memcpy,"ax",@progbits
	.align	2
	.globl	gsm_bm_memcpy
	.type	gsm_bm_memcpy, @function
gsm_bm_memcpy:
	li	a5,0
.L2:
	bne	a5,a2,.L3
	ret
.L3:
	add	a4,a1,a5
	lbu	a3,0(a4)
	add	a4,a0,a5
	addi	a5,a5,1
	sb	a3,0(a4)
	j	.L2
	.size	gsm_bm_memcpy, .-gsm_bm_memcpy
	.section	.text.gsm_bm_memset,"ax",@progbits
	.align	2
	.globl	gsm_bm_memset
	.type	gsm_bm_memset, @function
gsm_bm_memset:
	li	a5,0
.L5:
	bne	a5,a2,.L6
	ret
.L6:
	add	a4,a0,a5
	sb	a1,0(a4)
	addi	a5,a5,1
	j	.L5
	.size	gsm_bm_memset, .-gsm_bm_memset
	.section	.text.gsm_state_init,"ax",@progbits
	.align	2
	.globl	gsm_state_init
	.type	gsm_state_init, @function
gsm_state_init:
	addi	sp,sp,-16
	li	a2,648
	li	a1,0
	sw	s0,8(sp)
	sw	ra,12(sp)
	mv	s0,a0
	call	gsm_bm_memset
	li	a5,40
	sh	a5,622(s0)
	lw	ra,12(sp)
	lw	s0,8(sp)
	addi	sp,sp,16
	jr	ra
	.size	gsm_state_init, .-gsm_state_init
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
