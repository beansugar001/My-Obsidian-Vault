	.file	"preprocess.c"
	.option nopic
	.text
	.section	.text.Gsm_Preprocess,"ax",@progbits
	.align	2
	.globl	Gsm_Preprocess
	.type	Gsm_Preprocess, @function
Gsm_Preprocess:
	addi	sp,sp,-32
	sw	s3,16(sp)
	lh	a5,560(a0)
	lw	a4,564(a0)
	lh	s3,568(a0)
	li	t1,32768
	li	t0,-28672
	sw	s0,28(sp)
	sw	s1,24(sp)
	sw	s2,20(sp)
	sw	s4,12(sp)
	sw	s5,8(sp)
	li	a6,0
	addi	t2,t1,-33
	li	a7,16384
	addi	t0,t0,492
	li	s1,65536
	addi	s2,t1,-1
	li	s0,320
.L11:
	add	a3,a1,a6
	lh	a3,0(a3)
	srai	s4,a4,15
	slli	s4,s4,16
	srai	a3,a3,3
	slli	a3,a3,2
	sub	a5,a3,a5
	slli	a5,a5,16
	srai	s4,s4,16
	srai	a5,a5,16
	slli	s5,a5,15
	slli	a5,s4,15
	sub	a5,a4,a5
	slli	a5,a5,16
	srai	a5,a5,16
	mul	a5,a5,t2
	mul	a4,s4,t2
	add	a5,a5,a7
	srai	a5,a5,15
	add	a5,a5,s5
	add	a4,a5,a4
	mul	a5,s3,t0
	add	s4,a4,a7
	srai	s3,s4,15
	slli	s3,s3,16
	srai	s3,s3,16
	add	a5,a5,a7
	srai	a5,a5,15
	add	a5,s3,a5
	add	s4,a5,t1
	bltu	s4,s1,.L9
	mv	s4,s2
	bgt	a5,zero,.L10
	li	s4,-32768
.L10:
	add	a5,a2,a6
	sh	s4,0(a5)
	addi	a6,a6,2
	mv	a5,a3
	bne	a6,s0,.L11
	lw	s0,28(sp)
	sw	s3,568(a0)
	sh	a3,560(a0)
	sw	a4,564(a0)
	lw	s1,24(sp)
	lw	s2,20(sp)
	lw	s3,16(sp)
	lw	s4,12(sp)
	lw	s5,8(sp)
	addi	sp,sp,32
	jr	ra
.L9:
	slli	s4,a5,16
	srai	s4,s4,16
	j	.L10
	.size	Gsm_Preprocess, .-Gsm_Preprocess
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
