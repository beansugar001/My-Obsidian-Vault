	.file	"17.c"
	.option nopic
	.text
	.section	.text.startup,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	addi	sp,sp,-48
	lui t0,%hi(g_adj)
	addi t0,t0,%lo(g_adj)
	li	t1,1073741824
	sw	s0,44(sp)
	sw	s1,40(sp)
	sw	s2,36(sp)
	sw	s3,32(sp)
	sw	s4,28(sp)
	sw	s5,24(sp)
	sw	s6,20(sp)
	sw	s7,16(sp)
	sw	s8,12(sp)
	sw	s9,8(sp)
	sw	s10,4(sp)
	sw	s11,0(sp)
	mv	s1,t0
	li	s0,5
	li	t2,11
	li	t6,0
	li	t5,0
	li	a3,0
	addi	t1,t1,-1
	li	a2,64
.L2:
	andi	t4,t5,15
	andi	t3,t6,15
	addi	s9,a3,1
	andi	a6,a3,7
	addi	t4,t4,20
	addi	t3,t3,12
	mv	a4,s1
	li	a5,0
	andi	a1,s9,63
	andi	a0,s0,63
	andi	a7,t2,63
	addi	a6,a6,5
.L8:
	beq	a5,a3,.L42
	beq	a1,a5,.L43
	beq	a0,a5,.L44
	beq	a7,a5,.L45
	sw	t1,0(a4)
.L4:
	addi	a5,a5,1
	addi	a4,a4,4
	bne	a5,a2,.L8
	addi	t5,t5,7
	addi	t6,t6,3
	addi	t2,t2,1
	addi	s0,s0,1
	addi	s1,s1,256
	mv	a3,s9
	bne	s9,a5,.L2
	lui s3,%hi(g_dist)
	addi s3,s3,%lo(g_dist)
	li	t2,1073741824
	li	s6,16777216
	addi	s4,t2,-1
	lui s8,%hi(g_vis)
	addi s8,s8,%lo(g_vis)
	mv	t4,s3
	mv	s10,s3
	li	s5,0
	lui s7,%hi(g_dist+256)
	addi s7,s7,%lo(g_dist+256)
	lui s11,%hi(ok)
	addi s11,s11,%lo(ok)
	li	a6,64
	addi	t2,t2,-2
	li	t6,256
	addi	s6,s6,403
.L24:
 #APP
# 9 "common.h" 1
	rdcycle a0
# 0 "" 2
 #NO_APP
	lui a4,%hi(g_vis)
	addi a4,a4,%lo(g_vis)
	mv	a5,s3
.L10:
	sw	s4,0(a5)
	sw	zero,0(a4)
	addi	a5,a5,4
	addi	a4,a4,4
	bne	s7,a5,.L10
	sw	zero,0(s10)
	mv	a1,s9
.L11:
	mv	a3,s8
	mv	a7,s9
	mv	t1,s4
	li	a5,0
.L13:
	lw	a2,0(a3)
	slli	a4,a5,2
	add	a4,t4,a4
	addi	a3,a3,4
	bne	a2,zero,.L12
	lw	a4,0(a4)
	bgeu	a4,t1,.L12
	mv	a7,a5
	mv	t1,a4
.L12:
	addi	a5,a5,1
	bne	a5,a6,.L13
	beq	a7,a6,.L14
	slli	t3,a7,2
	lui a5,%hi(g_vis)
	addi a5,a5,%lo(g_vis)
	add	a5,a5,t3
	li	a4,1
	sw	a4,0(a5)
	slli	a7,a7,8
	mv	a3,s8
	li	a5,0
	add	t3,t4,t3
.L16:
	lw	a2,0(a3)
	add	a4,a5,a7
	add	a4,t0,a4
	addi	a3,a3,4
	bne	a2,zero,.L15
	lw	a4,0(a4)
	add	a2,t4,a5
	bgtu	a4,t2,.L15
	lw	t5,0(t3)
	lw	t1,0(a2)
	add	a4,a4,t5
	bgeu	a4,t1,.L15
	sw	a4,0(a2)
.L15:
	addi	a5,a5,4
	bne	a5,t6,.L16
	addi	a1,a1,-1
	bne	a1,zero,.L11
.L14:
 #APP
# 9 "common.h" 1
	rdcycle a3
# 0 "" 2
 #NO_APP
	lui a5,%hi(cycles)
	addi a5,a5,%lo(cycles)
	lw	a5,0(a5)
	lw	a4,0(s10)
	sub	a5,a5,a0
	add	a5,a5,a3
	lui a3,%hi(cycles)
	sw a5,%lo(cycles)(a3)
	bne	a4,zero,.L17
	lw	a0,0(s11)
.L18:
	lui a5,%hi(hash)
	addi a5,a5,%lo(hash)
	lw	s0,0(a5)
	lui s1,%hi(g_adj)
	addi s1,s1,%lo(g_adj)
	mv	t5,s3
	li	a7,0
	li	t1,0
.L22:
	lw	a1,0(t5)
	sub	t3,t1,s5
	seqz	t3,t3
	xor	s0,a1,s0
	mul	s0,s0,s6
	mv	a2,s1
	mv	a3,s3
	li	a4,0
	j	.L20
.L47:
	bne	a1,a5,.L19
	beq	a4,t1,.L19
	li	t3,1
.L19:
	addi	a4,a4,1
	addi	a3,a3,4
	addi	a2,a2,256
	beq	a4,a6,.L46
.L20:
	lw	a5,0(a3)
	lw	s2,0(a2)
	add	a5,a5,s2
	bleu	a1,a5,.L47
	addi	a4,a4,1
	li	a7,1
	li	a0,0
	addi	a3,a3,4
	addi	a2,a2,256
	bne	a4,a6,.L20
.L46:
	beq	t3,zero,.L26
	bleu	a1,t2,.L21
.L26:
	li	a7,1
	li	a0,0
.L21:
	addi	t1,t1,1
	addi	t5,t5,4
	addi	s1,s1,4
	bne	t1,a6,.L22
	lui a5,%hi(hash)
	sw s0,%lo(hash)(a5)
	beq	a7,zero,.L23
	lui a5,%hi(ok)
	sw a0,%lo(ok)(a5)
.L23:
	addi	s5,s5,1
	li	a5,25
	addi	s10,s10,4
	bne	s5,a5,.L24
	li	a5,536932352
	sw	s0,8(a5)
	lui a4,%hi(cycles)
	addi a4,a4,%lo(cycles)
	lw	a4,0(a4)
	lw	s0,44(sp)
	lw	s1,40(sp)
	sw	a4,12(a5)
	lw	a4,0(s11)
	lw	s2,36(sp)
	lw	s3,32(sp)
	sw	a4,20(a5)
	li	a4,1413627904
	addi	a4,a4,-2031
	sw	a4,0(a5)
	lw	a0,0(s11)
	lw	s4,28(sp)
	lw	s5,24(sp)
	lw	s6,20(sp)
	lw	s7,16(sp)
	lw	s8,12(sp)
	lw	s9,8(sp)
	lw	s10,4(sp)
	lw	s11,0(sp)
	seqz	a0,a0
	addi	sp,sp,48
	jr	ra
.L43:
	sw	a6,0(a4)
	j	.L4
.L42:
	sw	zero,0(a4)
	j	.L4
.L44:
	sw	t3,0(a4)
	j	.L4
.L45:
	sw	t4,0(a4)
	j	.L4
.L17:
	lui a5,%hi(ok)
	sw zero,%lo(ok)(a5)
	li	a0,0
	j	.L18
	.size	main, .-main
	.local	g_vis
	.comm	g_vis,256,4
	.local	g_dist
	.comm	g_dist,256,4
	.local	g_adj
	.comm	g_adj,16384,4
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
