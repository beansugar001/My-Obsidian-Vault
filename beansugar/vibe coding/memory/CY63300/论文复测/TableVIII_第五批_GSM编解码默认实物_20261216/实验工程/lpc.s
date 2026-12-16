	.file	"lpc.c"
	.option nopic
	.text
	.section	.text.Gsm_LPC_Analysis,"ax",@progbits
	.align	2
	.globl	Gsm_LPC_Analysis
	.type	Gsm_LPC_Analysis, @function
Gsm_LPC_Analysis:
	addi	sp,sp,-160
	li	a3,32768
	sw	s0,152(sp)
	sw	s1,148(sp)
	sw	s2,144(sp)
	sw	ra,156(sp)
	sw	s3,140(sp)
	sw	s4,136(sp)
	sw	s5,132(sp)
	sw	s6,128(sp)
	sw	s7,124(sp)
	sw	s8,120(sp)
	sw	s9,116(sp)
	sw	s10,112(sp)
	mv	s0,a2
	mv	s1,a1
	addi	s2,a1,320
	mv	a4,a1
	li	a0,0
	li	a6,-32768
	addi	a3,a3,-1
.L4:
	lh	a5,0(a4)
	bge	a5,zero,.L2
	beq	a5,a6,.L60
	neg	a5,a5
	slli	a5,a5,16
	srai	a5,a5,16
.L2:
	mv	a2,a5
	bge	a5,a0,.L3
	mv	a2,a0
.L3:
	slli	a0,a2,16
	addi	a4,a4,2
	srai	a0,a0,16
	bne	s2,a4,.L4
	beq	a0,zero,.L5
	slli	a0,a0,16
	sw	a1,12(sp)
	call	gsm_norm
	li	a5,4
	sub	a0,a5,a0
	slli	a0,a0,16
	srai	a0,a0,16
	lw	a1,12(sp)
	ble	a0,zero,.L5
	li	a5,2
	beq	a0,a5,.L6
	bgt	a0,a5,.L7
	li	a5,1
	beq	a0,a5,.L8
.L5:
	lh	t0,0(a1)
	lh	t2,2(a1)
	lh	s1,4(a1)
	mul	a2,t0,t0
	lh	a4,6(a1)
	lh	a5,8(a1)
	lh	a6,10(a1)
	lh	a3,12(a1)
	lh	a7,14(a1)
	add	s4,s1,a5
	addi	t1,a1,14
	add	s6,t2,a7
	mul	s3,t2,t2
	add	a2,a2,s3
	mul	s3,s1,s1
	add	a2,a2,s3
	mul	s3,a4,a4
	add	a2,a2,s3
	mul	s3,a5,a5
	add	a2,a2,s3
	mul	s3,a6,a6
	add	a2,a2,s3
	mul	s3,a3,a3
	add	a2,a2,s3
	mul	s3,a7,a7
	add	a2,a2,s3
	add	s3,t0,s1
	mul	s4,s4,a4
	mul	s3,s3,t2
	add	s3,s3,s4
	mul	s4,a3,a7
	add	s3,s3,s4
	add	s4,a5,a3
	mul	s4,s4,a6
	mul	s5,a5,a3
	add	s3,s3,s4
	mul	s4,a6,a7
	add	s5,s5,s4
	add	s4,t0,a5
	mul	s4,s4,s1
	add	s5,s5,s4
	add	s4,t2,a6
	mul	s4,s4,a4
	add	s5,s5,s4
	add	s4,t0,a3
	mul	s6,s6,a5
	mul	s4,s4,a4
	add	s4,s4,s6
	mul	s6,s1,a6
	mul	a5,t0,a5
	add	s4,s4,s6
	mul	s6,t2,a6
	add	a5,a5,s6
	mul	s6,s1,a3
	mul	a4,a4,a7
	add	a5,a5,s6
	add	a5,a5,a4
	mul	a4,t0,a6
	mul	a6,t2,a3
	mul	s1,s1,a7
	add	a4,a4,a6
	mul	t2,t2,a7
	add	a4,a4,s1
	addi	s1,a1,318
	mul	a3,t0,a3
	mul	a7,t0,a7
	add	a3,a3,t2
	li	t2,0
.L11:
	addi	t1,t1,2
	lh	a6,0(t1)
	mul	t0,a6,a6
	add	a2,a2,t0
	lh	t0,-2(t1)
	mul	t0,t0,a6
	add	s3,s3,t0
	lh	t0,-4(t1)
	mul	t0,t0,a6
	add	s5,s5,t0
	lh	t0,-6(t1)
	mul	t0,t0,a6
	add	s4,s4,t0
	lh	t0,-8(t1)
	mul	t0,t0,a6
	add	a5,a5,t0
	lh	t0,-10(t1)
	mul	t0,t0,a6
	add	a4,a4,t0
	lh	t0,-12(t1)
	mul	t0,t0,a6
	add	a3,a3,t0
	lh	t0,-14(t1)
	mul	t0,t0,a6
	add	a7,a7,t0
	lh	t0,-16(t1)
	mul	a6,t0,a6
	add	t2,t2,a6
	bne	t1,s1,.L11
	addi	s1,sp,76
	sw	a5,92(sp)
	sw	a2,76(sp)
	sw	s3,80(sp)
	sw	s5,84(sp)
	sw	s4,88(sp)
	sw	a4,96(sp)
	sw	a3,100(sp)
	sw	a7,104(sp)
	sw	t2,108(sp)
	addi	s6,sp,36
	mv	a5,s1
.L12:
	addi	a5,a5,-4
	bne	s6,a5,.L13
	bgt	a0,zero,.L15
.L14:
	lw	a0,76(sp)
	bne	a0,zero,.L16
	addi	a4,s0,16
	mv	a5,s0
.L17:
	bne	a5,a4,.L19
.L20:
	li	a5,32768
	li	a1,-24576
	li	a0,20480
	li	a6,-12288
	addi	a7,s0,16
	mv	a4,s0
	addi	a1,a1,-1536
	addi	a0,a0,1637
	addi	t1,a5,-1639
	addi	a6,a6,1229
	li	t0,-32768
	addi	a2,a5,-1
.L43:
	lh	a3,0(a4)
	mv	a5,a3
	bge	a3,zero,.L38
	beq	a3,t0,.L66
	neg	a5,a3
	slli	a5,a5,16
	srai	a5,a5,16
.L38:
	bgt	a5,a0,.L40
	srai	a5,a5,1
.L41:
	bge	a3,zero,.L42
	neg	a5,a5
	slli	a5,a5,16
	srai	a5,a5,16
.L42:
	sh	a5,0(a4)
	addi	a4,a4,2
	bne	a4,a7,.L43
	lh	a5,0(s0)
	li	a4,20480
	li	a3,31
	mul	a5,a5,a4
	li	a4,63
	srai	a5,a5,15
	addi	a5,a5,256
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L44
	li	a3,-32
	mv	a4,a5
	bge	a5,a3,.L45
	li	a4,-32
.L45:
	addi	a4,a4,32
	slli	a4,a4,16
	srai	a4,a4,16
.L44:
	lh	a5,2(s0)
	sh	a4,0(s0)
	li	a4,20480
	mul	a5,a5,a4
	li	a3,31
	li	a4,63
	srai	a5,a5,15
	addi	a5,a5,256
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L46
	li	a3,-32
	mv	a4,a5
	bge	a5,a3,.L47
	li	a4,-32
.L47:
	addi	a4,a4,32
	slli	a4,a4,16
	srai	a4,a4,16
.L46:
	lh	a5,4(s0)
	sh	a4,2(s0)
	li	a4,20480
	mul	a5,a5,a4
	li	a4,4096
	addi	a4,a4,-1792
	li	a3,15
	srai	a5,a5,15
	add	a5,a5,a4
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	li	a4,31
	bgt	a5,a3,.L48
	li	a3,-16
	mv	a4,a5
	bge	a5,a3,.L49
	li	a4,-16
.L49:
	addi	a4,a4,16
	slli	a4,a4,16
	srai	a4,a4,16
.L48:
	lh	a5,6(s0)
	sh	a4,4(s0)
	li	a4,20480
	mul	a5,a5,a4
	li	a4,-4096
	addi	a4,a4,1792
	li	a3,15
	srai	a5,a5,15
	add	a5,a5,a4
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	li	a4,31
	bgt	a5,a3,.L50
	li	a3,-16
	mv	a4,a5
	bge	a5,a3,.L51
	li	a4,-16
.L51:
	addi	a4,a4,16
	slli	a4,a4,16
	srai	a4,a4,16
.L50:
	lh	a5,8(s0)
	sh	a4,6(s0)
	li	a4,12288
	addi	a4,a4,1676
	mul	a5,a5,a4
	li	a3,7
	li	a4,15
	srai	a5,a5,15
	addi	a5,a5,350
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L52
	li	a3,-8
	mv	a4,a5
	bge	a5,a3,.L53
	li	a4,-8
.L53:
	addi	a4,a4,8
	slli	a4,a4,16
	srai	a4,a4,16
.L52:
	lh	a5,10(s0)
	sh	a4,8(s0)
	li	a4,16384
	addi	a4,a4,-1024
	mul	a5,a5,a4
	li	a3,7
	li	a4,15
	srai	a5,a5,15
	addi	a5,a5,-1536
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L54
	li	a3,-8
	mv	a4,a5
	bge	a5,a3,.L55
	li	a4,-8
.L55:
	addi	a4,a4,8
	slli	a4,a4,16
	srai	a4,a4,16
.L54:
	lh	a5,12(s0)
	sh	a4,10(s0)
	li	a4,8192
	addi	a4,a4,342
	mul	a5,a5,a4
	li	a3,3
	li	a4,7
	srai	a5,a5,15
	addi	a5,a5,-85
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L56
	li	a3,-4
	mv	a4,a5
	bge	a5,a3,.L57
	li	a4,-4
.L57:
	addi	a4,a4,4
	slli	a4,a4,16
	srai	a4,a4,16
.L56:
	lh	a5,14(s0)
	sh	a4,12(s0)
	li	a4,8192
	addi	a4,a4,844
	mul	a5,a5,a4
	li	a3,3
	li	a4,7
	srai	a5,a5,15
	addi	a5,a5,-888
	slli	a5,a5,16
	srai	a5,a5,16
	srai	a5,a5,9
	bgt	a5,a3,.L58
	li	a3,-4
	mv	a4,a5
	bge	a5,a3,.L59
	li	a4,-4
.L59:
	addi	a4,a4,4
	slli	a4,a4,16
	srai	a4,a4,16
.L58:
	sh	a4,14(s0)
	lw	ra,156(sp)
	lw	s0,152(sp)
	lw	s1,148(sp)
	lw	s2,144(sp)
	lw	s3,140(sp)
	lw	s4,136(sp)
	lw	s5,132(sp)
	lw	s6,128(sp)
	lw	s7,124(sp)
	lw	s8,120(sp)
	lw	s9,116(sp)
	lw	s10,112(sp)
	addi	sp,sp,160
	jr	ra
.L60:
	mv	a5,a3
	j	.L2
.L7:
	li	a5,3
	beq	a0,a5,.L9
	li	a5,4
	bne	a0,a5,.L5
.L10:
	lh	a5,0(s1)
	addi	s1,s1,2
	addi	a5,a5,8
	srai	a5,a5,4
	sh	a5,-2(s1)
	bne	s2,s1,.L10
	j	.L5
.L8:
	lh	a5,0(s1)
	addi	s1,s1,2
	addi	a5,a5,1
	srai	a5,a5,1
	sh	a5,-2(s1)
	bne	s2,s1,.L8
	j	.L5
.L6:
	lh	a5,0(s1)
	addi	s1,s1,2
	addi	a5,a5,2
	srai	a5,a5,2
	sh	a5,-2(s1)
	bne	s2,s1,.L6
	j	.L5
.L9:
	lh	a5,0(s1)
	addi	s1,s1,2
	addi	a5,a5,4
	srai	a5,a5,3
	sh	a5,-2(s1)
	bne	s2,s1,.L9
	j	.L5
.L13:
	lw	a4,36(a5)
	slli	a4,a4,1
	sw	a4,36(a5)
	j	.L12
.L18:
	addi	a1,a1,2
	lh	a5,-2(a1)
	sll	a5,a5,a0
	sh	a5,-2(a1)
.L15:
	bne	a1,s2,.L18
	j	.L14
.L19:
	addi	a5,a5,2
	sh	zero,-2(a5)
	j	.L17
.L16:
	call	gsm_norm
	addi	a4,sp,16
	addi	a2,s1,36
	mv	a3,a4
.L21:
	lw	a5,0(s1)
	addi	s1,s1,4
	addi	a4,a4,2
	sll	a5,a5,a0
	srai	a5,a5,16
	sh	a5,-2(a4)
	bne	a2,s1,.L21
	li	a5,2
	li	a4,16
.L22:
	add	a1,a3,a5
	lhu	a1,0(a1)
	addi	a2,sp,56
	add	a2,a2,a5
	sh	a1,0(a2)
	addi	a5,a5,2
	bne	a5,a4,.L22
	li	a5,0
	li	a4,18
.L23:
	add	a1,a3,a5
	lhu	a1,0(a1)
	add	a2,s6,a5
	addi	a5,a5,2
	sh	a1,0(a2)
	bne	a5,a4,.L23
	li	s4,32768
	mv	s2,s0
	li	s3,1
	li	s9,-32768
	addi	s5,s4,-1
	li	s8,8
	li	s7,16384
.L24:
	lh	s1,38(sp)
	mv	a0,s1
	bge	s1,zero,.L25
	mv	a0,s5
	beq	s1,s9,.L25
	neg	a0,s1
	slli	a0,a0,16
	srai	a0,a0,16
.L25:
	lh	s10,36(sp)
	bge	s10,a0,.L26
	li	a5,9
.L27:
	addi	s2,s2,2
	sh	zero,-2(s2)
	addi	s3,s3,1
	bne	s3,a5,.L27
	j	.L20
.L26:
	mv	a1,s10
	call	gsm_div
	bgt	s1,zero,.L28
.L95:
	sh	a0,0(s2)
	beq	s3,s8,.L20
	lh	a2,0(s2)
	li	a5,65536
	mul	a1,s1,a2
	add	a1,a1,s7
	srai	a1,a1,15
	slli	a1,a1,16
	srai	a1,a1,16
	add	a1,s10,a1
	add	a4,a1,s4
	blt	a4,a5,.L30
	mv	a5,s5
	bgt	a1,zero,.L31
	li	a5,-32768
.L31:
	sh	a5,36(sp)
	addi	a0,sp,56
	mv	a1,s6
	li	a6,1
	li	a7,65536
	sub	t1,s8,s3
.L36:
	lh	t0,2(a0)
	lh	a4,4(a1)
	addi	a6,a6,1
	mul	a3,a2,t0
	add	a3,a3,s7
	srai	a3,a3,15
	slli	a3,a3,16
	srai	a3,a3,16
	add	a3,a3,a4
	add	a5,a3,s4
	bltu	a5,a7,.L32
	mv	a5,s5
	bgt	a3,zero,.L33
	li	a5,-32768
.L33:
	sh	a5,2(a1)
	mul	a5,a2,a4
	add	a5,a5,s7
	srai	a5,a5,15
	slli	a5,a5,16
	srai	a5,a5,16
	add	a5,a5,t0
	add	a4,a5,s4
	bltu	a4,a7,.L34
	mv	a4,s5
	bgt	a5,zero,.L35
	li	a4,-32768
.L35:
	sh	a4,2(a0)
	addi	a1,a1,2
	addi	a0,a0,2
	ble	a6,t1,.L36
	addi	s3,s3,1
	addi	s2,s2,2
	j	.L24
.L28:
	neg	a0,a0
	j	.L95
.L30:
	slli	a5,a1,16
	srai	a5,a5,16
	j	.L31
.L32:
	slli	a5,a3,16
	srai	a5,a5,16
	j	.L33
.L34:
	slli	a4,a5,16
	srai	a4,a4,16
	j	.L35
.L40:
	bgt	a5,t1,.L39
	add	a5,a5,a6
.L96:
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L41
.L66:
	mv	a5,a2
.L39:
	add	a5,a5,a1
	slli	a5,a5,16
	srai	a5,a5,16
	slli	a5,a5,2
	j	.L96
	.size	Gsm_LPC_Analysis, .-Gsm_LPC_Analysis
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
