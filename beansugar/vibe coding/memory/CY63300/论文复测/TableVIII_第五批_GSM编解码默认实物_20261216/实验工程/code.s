	.file	"code.c"
	.option nopic
	.text
	.section	.text.Gsm_Coder,"ax",@progbits
	.align	2
	.globl	Gsm_Coder
	.type	Gsm_Coder, @function
Gsm_Coder:
	addi	sp,sp,-400
	sw	s0,392(sp)
	mv	s0,a2
	addi	a2,sp,16
	sw	ra,396(sp)
	sw	s1,388(sp)
	sw	s3,380(sp)
	sw	s4,376(sp)
	mv	s3,a0
	sw	s5,372(sp)
	sw	s6,368(sp)
	sw	s7,364(sp)
	mv	s6,a3
	mv	s7,a4
	sw	s8,360(sp)
	sw	s9,356(sp)
	mv	s8,a5
	mv	s9,a6
	sw	s10,352(sp)
	sw	s11,348(sp)
	mv	s10,a7
	sw	s2,384(sp)
	call	Gsm_Preprocess
	mv	a2,s0
	addi	a1,sp,16
	mv	a0,s3
	call	Gsm_LPC_Analysis
	mv	a1,s0
	addi	a2,sp,16
	mv	a0,s3
	call	Gsm_Short_Term_Analysis_Filter
	addi	s4,s3,320
	addi	s1,sp,16
	li	s0,0
	mv	t1,s4
	lla	s5,e.2209+10
	li	s11,13
.L5:
	addi	s2,s4,-80
	add	a5,s6,s0
	add	a6,s7,s0
	mv	a4,s2
	mv	a3,s5
	mv	a2,s2
	mv	a1,s1
	mv	a0,s3
	sw	t1,12(sp)
	call	Gsm_Long_Term_Predictor
	mul	a4,s0,s11
	add	a3,s8,s0
	add	a2,s9,s0
	mv	a1,s5
	mv	a0,s3
	add	a4,s10,a4
	call	Gsm_RPE_Encoding
	lw	t1,12(sp)
	li	a5,32768
	lla	a4,e.2209
	addi	t2,a5,-1
	li	t0,65536
	li	a7,32768
.L4:
	lh	a3,0(s2)
	lh	a5,10(a4)
	add	a5,a5,a3
	add	a3,a5,a7
	bltu	a3,t0,.L2
	mv	a3,t2
	bgt	a5,zero,.L3
	li	a3,-32768
.L3:
	sh	a3,0(s2)
	addi	s2,s2,2
	addi	a4,a4,2
	bne	s4,s2,.L4
	addi	s0,s0,2
	li	a5,8
	addi	s4,s4,80
	addi	s1,s1,80
	bne	s0,a5,.L5
	mv	a0,s3
	li	a2,240
	mv	a1,t1
	call	gsm_bm_memcpy
	lw	ra,396(sp)
	lw	s0,392(sp)
	lw	s1,388(sp)
	lw	s2,384(sp)
	lw	s3,380(sp)
	lw	s4,376(sp)
	lw	s5,372(sp)
	lw	s6,368(sp)
	lw	s7,364(sp)
	lw	s8,360(sp)
	lw	s9,356(sp)
	lw	s10,352(sp)
	lw	s11,348(sp)
	addi	sp,sp,400
	jr	ra
.L2:
	slli	a3,a5,16
	srai	a3,a3,16
	j	.L3
	.size	Gsm_Coder, .-Gsm_Coder
	.section	.bss.e.2209,"aw",@nobits
	.align	2
	.type	e.2209, @object
	.size	e.2209, 100
e.2209:
	.zero	100
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
