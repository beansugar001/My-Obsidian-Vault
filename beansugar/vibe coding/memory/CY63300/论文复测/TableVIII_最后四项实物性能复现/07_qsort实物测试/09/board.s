	.file	"09.c"
	.option nopic
	.text
	.section	.text.startup,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	addi	sp,sp,-64
	li	a5,-889274368
	li	a4,1073741824
	sw	s0,60(sp)
	sw	s9,24(sp)
	li	s0,1662976
	addi	s9,a5,-1346
	li	t2,1013903360
	addi	a4,a4,-2
	li	t0,16777216
	addi	a5,a5,-1341
	sw	s1,56(sp)
	sw	s2,52(sp)
	sw	s7,32(sp)
	sw	s8,28(sp)
	sw	s11,16(sp)
	sw	s3,48(sp)
	sw	s4,44(sp)
	sw	s5,40(sp)
	sw	s6,36(sp)
	sw	s10,20(sp)
	li	s2,4096
	lui t6,%hi(g_arr+16384)
	addi t6,t6,%lo(g_arr+16384)
	lui s11,%hi(ok)
	addi s11,s11,%lo(ok)
	addi	s0,s0,1549
	addi	t2,t2,863
	li	s1,1
	sw	a4,8(sp)
	lui s8,%hi(g_stack_lo)
	addi s8,s8,%lo(g_stack_lo)
	lui s7,%hi(g_stack_hi)
	addi s7,s7,%lo(g_stack_hi)
	addi	t0,t0,403
	sw	a5,12(sp)
.L25:
	lui a4,%hi(g_arr)
	addi a4,a4,%lo(g_arr)
	mv	t1,a4
	mv	a3,a4
	mv	a5,s9
	li	t4,0
	li	t5,0
.L2:
	mul	a5,a5,s0
	addi	a3,a3,4
	add	a5,a5,t2
	sw	a5,-4(a3)
	xor	t5,t5,a5
	add	t4,t4,a5
	bne	a3,t6,.L2
 #APP
# 9 "common.h" 1
	rdcycle s10
# 0 "" 2
 #NO_APP
	lui a5,%hi(g_stack_lo)
	sw zero,%lo(g_stack_lo)(a5)
	li	a5,4096
	addi	a3,a5,-1
	li	s3,1
	lui a2,%hi(g_stack_hi)
	sw a3,%lo(g_stack_hi)(a2)
	mv	s6,a3
	li	s5,0
	addi	s4,s3,-1
.L18:
	blt	s5,s6,.L4
	lw	a5,8(sp)
	add	a5,s3,a5
	slli	a5,a5,2
	add	a3,a5,s8
	mv	s3,s4
	add	a5,s7,a5
	beq	s4,zero,.L6
.L5:
	lw	s5,0(a3)
	lw	s6,0(a5)
	addi	s4,s4,-1
	addi	a3,a3,-4
	addi	a5,a5,-4
	blt	s5,s6,.L4
	mv	s3,s4
	bne	s4,zero,.L5
.L6:
 #APP
# 9 "common.h" 1
	rdcycle a7
# 0 "" 2
 #NO_APP
	lui a2,%hi(g_arr)
	addi a2,a2,%lo(g_arr)
	li	a3,1
	li	a0,0
	li	a1,0
	li	a6,1
	j	.L20
.L21:
	addi	a2,a2,4
	addi	a3,a3,1
.L20:
	lw	a5,0(a2)
	xor	a1,a1,a5
	add	a0,a0,a5
	beq	a3,s1,.L21
	lw	t1,-4(a2)
	slt	a5,a5,t1
	addi	a5,a5,-1
	and	a6,a6,a5
	bne	a3,s2,.L21
	beq	t5,a1,.L47
	li	a6,0
.L23:
	lui a5,%hi(cycles)
	addi a5,a5,%lo(cycles)
	lw	a3,0(a5)
	lw	a2,0(s11)
	lui a5,%hi(hash)
	addi a5,a5,%lo(hash)
	sub	s10,a3,s10
	lw	a5,0(a5)
	add	a7,s10,a7
	and	a6,a2,a6
	lui a3,%hi(cycles)
	sw a7,%lo(cycles)(a3)
	lui a3,%hi(ok)
	sw a6,%lo(ok)(a3)
.L24:
	lw	a3,0(a4)
	addi	a4,a4,4
	xor	a5,a5,a3
	mul	a5,a5,t0
	bne	a4,t6,.L24
	lui a4,%hi(hash)
	sw a5,%lo(hash)(a4)
	lw	a4,12(sp)
	addi	s9,s9,1
	bne	s9,a4,.L25
	li	a4,536932352
	sw	a5,8(a4)
	lui a5,%hi(cycles)
	addi a5,a5,%lo(cycles)
	lw	a5,0(a5)
	lw	s0,60(sp)
	lw	s1,56(sp)
	sw	a5,12(a4)
	lw	a5,0(s11)
	lw	s2,52(sp)
	lw	s3,48(sp)
	sw	a5,20(a4)
	li	a5,1413627904
	addi	a5,a5,-2039
	sw	a5,0(a4)
	lw	a0,0(s11)
	lw	s4,44(sp)
	lw	s5,40(sp)
	lw	s6,36(sp)
	lw	s7,32(sp)
	lw	s8,28(sp)
	lw	s9,24(sp)
	lw	s10,20(sp)
	lw	s11,16(sp)
	seqz	a0,a0
	addi	sp,sp,64
	jr	ra
.L4:
	add	a5,s5,s6
	srai	a5,a5,1
	slli	a5,a5,2
	add	a5,a5,t1
	lw	a1,0(a5)
	mv	a2,s6
	mv	a3,s5
.L7:
	bgt	a3,a2,.L11
	slli	a5,a3,2
	add	a0,a5,t1
	lw	a6,0(a0)
	addi	a5,a5,4
	add	a5,a5,t1
	ble	a1,a6,.L48
.L8:
	mv	a0,a5
	addi	a5,a5,4
	lw	a6,-4(a5)
	addi	a3,a3,1
	bgt	a1,a6,.L8
	slli	a5,a2,2
	add	t3,a5,t1
	lw	a7,0(t3)
	bge	a1,a7,.L9
.L26:
	addi	a5,a5,-4
	add	a5,a5,t1
.L10:
	mv	t3,a5
	addi	a5,a5,-4
	lw	a7,4(a5)
	addi	a2,a2,-1
	blt	a1,a7,.L10
.L9:
	bge	a2,a3,.L27
.L11:
	ble	a2,s5,.L14
	slli	s4,s4,2
	add	s4,s7,s4
	sw	a2,0(s4)
	mv	a5,s7
	blt	a3,s6,.L15
.L16:
	addi	s4,s3,-1
	slli	a5,s4,2
	add	a3,s8,a5
	add	a5,s7,a5
	lw	s5,0(a3)
	lw	s6,0(a5)
	j	.L18
.L48:
	slli	a5,a2,2
	add	t3,a5,t1
	lw	a7,0(t3)
	blt	a1,a7,.L26
.L27:
	sw	a7,0(a0)
	sw	a6,0(t3)
	addi	a3,a3,1
	addi	a2,a2,-1
	j	.L7
.L14:
	bge	a3,s6,.L17
	mv	s3,s4
	mv	a5,s7
.L15:
	slli	a2,s3,2
	add	a1,s8,a2
	add	a5,a5,a2
	addi	s3,s3,1
	sw	a3,0(a1)
	sw	s6,0(a5)
	mv	s5,a3
	addi	s4,s3,-1
	j	.L18
.L17:
	beq	s4,zero,.L6
	mv	s3,s4
	j	.L16
.L47:
	sub	a5,t4,a0
	seqz	a5,a5
	neg	a5,a5
	and	a6,a6,a5
	j	.L23
	.size	main, .-main
	.local	g_stack_hi
	.comm	g_stack_hi,256,4
	.local	g_stack_lo
	.comm	g_stack_lo,256,4
	.local	g_arr
	.comm	g_arr,16384,4
	.data
	.align	2
	.type	ok, @object
	.size	ok, 4
ok:
	.word	1
	.local	cycles
	.comm	cycles,4,4
	.align	2
	.type	hash, @object
	.size	hash, 4
hash:
	.word	-2128831035
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
