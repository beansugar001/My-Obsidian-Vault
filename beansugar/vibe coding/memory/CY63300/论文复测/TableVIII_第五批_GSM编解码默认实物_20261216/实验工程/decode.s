	.file	"decode.c"
	.option nopic
	.text
	.section	.text.Gsm_Decoder,"ax",@progbits
	.align	2
	.globl	Gsm_Decoder
	.type	Gsm_Decoder, @function
Gsm_Decoder:
	addi	sp,sp,-480
	sw	s3,460(sp)
	addi	s3,sp,96
	sw	s0,472(sp)
	sw	s1,468(sp)
	sw	s2,464(sp)
	sw	s4,456(sp)
	sw	s5,452(sp)
	sw	s6,448(sp)
	sw	s7,444(sp)
	sw	s8,440(sp)
	sw	s9,436(sp)
	sw	s10,432(sp)
	sw	s11,428(sp)
	mv	s2,a7
	sw	ra,476(sp)
	mv	s1,a0
	mv	s5,a1
	mv	s7,a2
	mv	s8,a3
	mv	s11,a4
	addi	s4,a0,240
	li	s0,0
	mv	s6,s3
	li	a7,13
	addi	s10,a0,320
	li	s9,8
.L3:
	mul	a3,s0,a7
	add	a1,a5,s0
	add	a2,s11,s0
	lh	a2,0(a2)
	lh	a1,0(a1)
	addi	a4,sp,16
	mv	a0,s1
	sw	a5,12(sp)
	sw	a6,8(sp)
	add	a3,a6,a3
	call	Gsm_RPE_Decoding
	add	a2,s8,s0
	add	a1,s7,s0
	lh	a2,0(a2)
	lh	a1,0(a1)
	mv	a4,s4
	addi	a3,sp,16
	mv	a0,s1
	call	Gsm_Long_Term_Synthesis_Filtering
	lw	a5,12(sp)
	lw	a6,8(sp)
	mv	a4,s4
	mv	a3,s3
	li	a7,13
.L2:
	lhu	a2,0(a4)
	addi	a4,a4,2
	addi	a3,a3,2
	sh	a2,-2(a3)
	bne	s10,a4,.L2
	addi	s0,s0,2
	addi	s3,s3,80
	bne	s0,s9,.L3
	mv	a3,s2
	mv	a2,s6
	mv	a0,s1
	mv	a1,s5
	call	Gsm_Short_Term_Synthesis_Filter
	lh	a5,642(s1)
	li	a3,32768
	li	a2,28672
	addi	a6,s2,320
	addi	a2,a2,-492
	li	a7,16384
	li	a0,65536
	addi	t1,a3,-1
	addi	t0,a3,-8
.L4:
	bne	a6,s2,.L9
	lw	ra,476(sp)
	lw	s0,472(sp)
	sh	a5,642(s1)
	lw	s2,464(sp)
	lw	s1,468(sp)
	lw	s3,460(sp)
	lw	s4,456(sp)
	lw	s5,452(sp)
	lw	s6,448(sp)
	lw	s7,444(sp)
	lw	s8,440(sp)
	lw	s9,436(sp)
	lw	s10,432(sp)
	lw	s11,428(sp)
	addi	sp,sp,480
	jr	ra
.L9:
	mul	a5,a5,a2
	lh	a1,0(s2)
	add	a5,a5,a7
	srai	a4,a5,15
	slli	a5,a4,16
	add	a4,a1,a4
	add	t2,a4,a3
	srai	a5,a5,16
	bltu	t2,a0,.L5
	mv	a5,t1
	bgt	a4,zero,.L6
	li	a5,-32768
.L6:
	slli	a4,a5,1
	add	a1,a4,a3
	bltu	a1,a0,.L7
	mv	a1,t0
	bgt	a4,zero,.L8
	li	a1,-32768
.L8:
	sh	a1,0(s2)
	addi	s2,s2,2
	j	.L4
.L5:
	add	a5,a5,a1
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L6
.L7:
	andi	a4,a4,-8
	slli	a1,a4,16
	srai	a1,a1,16
	j	.L8
	.size	Gsm_Decoder, .-Gsm_Decoder
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
