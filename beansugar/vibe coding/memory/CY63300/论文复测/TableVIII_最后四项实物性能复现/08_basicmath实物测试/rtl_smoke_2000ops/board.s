	.file	"10.c"
	.option nopic
	.text
	.section	.text.startup,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	addi	sp,sp,-48
	sw	s3,32(sp)
	sw	s4,28(sp)
	sw	s5,24(sp)
	li	t4,65536
	li	a7,16777216
	li	s5,8192
	li	s4,368640
	li	s3,200704
	sw	s0,44(sp)
	sw	s1,40(sp)
	sw	s2,36(sp)
	sw	s6,20(sp)
	sw	s7,16(sp)
	sw	s8,12(sp)
	sw	s9,8(sp)
	sw	s10,4(sp)
	li	s6,6
	li	s0,13
	lui s8,%hi(hash)
	addi s8,s8,%lo(hash)
	lui s2,%hi(ok)
	addi s2,s2,%lo(ok)
	lui s7,%hi(cycles)
	addi s7,s7,%lo(cycles)
	addi	t4,t4,-1
	addi	a7,a7,403
	li	t2,360
	li	t0,1144
	li	s1,2
	addi	s5,s5,1808
	addi	s4,s4,1360
	addi	s3,s3,-691
.L16:
 #APP
# 9 "common.h" 1
	rdcycle s9
# 0 "" 2
 #NO_APP
	lw	a0,0(s8)
	lw	t5,0(s2)
	addi	t3,s0,-10
	mv	t1,s6
	li	t6,0
.L14:
	addi	a1,t3,-3
	addi	a6,t1,-6
.L8:
	and	a2,a6,t4
	li	a5,1073741824
.L2:
	srli	a5,a5,2
	bltu	a2,a5,.L2
	beq	a5,zero,.L3
	mv	s10,a2
	li	a4,0
.L5:
	add	a3,a4,a5
	srli	a4,a4,1
	bgtu	a3,s10,.L4
	add	a4,a4,a5
	sub	s10,s10,a3
.L4:
	srli	a5,a5,2
	bne	a5,zero,.L5
	mul	a5,a4,a4
	xor	a0,a0,a4
	mul	a0,a0,a7
	bleu	a5,a2,.L37
.L6:
	li	t6,1
	li	t5,0
.L7:
	addi	a6,a6,1
	bne	t1,a6,.L8
	mv	a4,a1
.L9:
	remu	a5,a4,t2
	addi	a4,a4,1
	mul	a5,a5,t0
	xor	a0,a5,a0
	mul	a0,a0,a7
	bne	t3,a4,.L9
	andi	a1,a1,1
	addi	a1,a1,4
	slli	a4,a1,8
	slli	a1,a1,10
	sub	a1,a4,a1
	slli	a2,a1,1
	li	a3,12
	mul	a6,a4,a4
	srai	a6,a6,8
	mul	a5,a4,a6
	slli	s10,a6,2
	sub	s10,a6,s10
	slli	a1,a6,1
	add	a6,a1,a6
	add	a2,a2,a6
	addi	a2,a2,256
	srai	a5,a5,8
	add	a5,a5,s10
	add	a5,a5,a4
	addi	a5,a5,-768
	j	.L10
.L12:
	mul	a1,a4,a4
	srai	a1,a1,8
	mul	a5,a1,a4
	slli	s10,a1,2
	slli	a2,a1,1
	sub	s10,a1,s10
	add	a2,a2,a1
	add	a2,a2,a6
	addi	a2,a2,256
	srai	a5,a5,8
	add	a5,a5,s10
	add	a5,a5,a4
	addi	a5,a5,-768
	beq	a2,zero,.L11
.L10:
	slli	a5,a5,8
	div	a5,a5,a2
	addi	a3,a3,-1
	sub	a4,a4,a5
	slli	a6,a4,2
	sub	a6,a4,a6
	slli	a6,a6,1
	beq	a5,zero,.L11
	bne	a3,zero,.L12
.L11:
	xor	a0,a4,a0
	addi	a4,a4,-767
	mul	a0,a0,a7
	bleu	a4,s1,.L13
	li	t6,1
	li	t5,0
.L13:
	addi	t3,t3,1
	addi	t1,t1,37
	bne	s0,t3,.L14
	lui a5,%hi(hash)
	sw a0,%lo(hash)(a5)
	beq	t6,zero,.L15
	lui a5,%hi(ok)
	sw t5,%lo(ok)(a5)
.L15:
 #APP
# 9 "common.h" 1
	rdcycle a4
# 0 "" 2
 #NO_APP
	lw	a5,0(s7)
	add	s0,s0,s5
	add	s6,s6,s4
	sub	a5,a5,s9
	add	a5,a5,a4
	lui a4,%hi(cycles)
	sw a5,%lo(cycles)(a4)
	bne	s0,s3,.L16
	lw	a4,0(s8)
	li	a5,536932352
	lw	s0,44(sp)
	sw	a4,8(a5)
	lw	a4,0(s7)
	lw	s1,40(sp)
	lw	s3,32(sp)
	sw	a4,12(a5)
	lw	a4,0(s2)
	lw	s4,28(sp)
	lw	s5,24(sp)
	sw	a4,20(a5)
	li	a4,1413627904
	addi	a4,a4,-2038
	sw	a4,0(a5)
	lw	a0,0(s2)
	lw	s6,20(sp)
	lw	s2,36(sp)
	lw	s7,16(sp)
	lw	s8,12(sp)
	lw	s9,8(sp)
	lw	s10,4(sp)
	seqz	a0,a0
	addi	sp,sp,48
	jr	ra
.L37:
	addi	a4,a4,1
	mul	a4,a4,a4
	bltu	a2,a4,.L7
	j	.L6
.L3:
	li	a4,1
	mul	a0,a0,a7
	bltu	a2,a4,.L7
	j	.L6
	.size	main, .-main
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
