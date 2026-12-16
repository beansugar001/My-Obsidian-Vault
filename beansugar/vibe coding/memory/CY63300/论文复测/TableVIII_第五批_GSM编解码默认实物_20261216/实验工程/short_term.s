	.file	"short_term.c"
	.option nopic
	.text
	.section	.text.Decoding_of_the_coded_Log_Area_Ratios,"ax",@progbits
	.align	2
	.type	Decoding_of_the_coded_Log_Area_Ratios, @function
Decoding_of_the_coded_Log_Area_Ratios:
	lh	a4,0(a0)
	li	a3,32768
	addi	a3,a3,-32
	addi	a5,a4,-32
	add	a4,a4,a3
	li	a3,65536
	bltu	a4,a3,.L2
	li	a4,-1024
	bgt	a5,zero,.L3
	li	a4,0
.L3:
	li	a5,12288
	addi	a3,a5,819
	mul	a4,a4,a3
	li	a5,16384
	li	a2,32768
	addi	a2,a2,-32
	add	a4,a4,a5
	srai	a4,a4,15
	slli	a4,a4,1
	sh	a4,0(a1)
	lh	a5,2(a0)
	addi	a4,a5,-32
	add	a5,a5,a2
	li	a2,65536
	bltu	a5,a2,.L4
	li	a5,-1024
	bgt	a4,zero,.L5
	li	a5,0
.L5:
	mul	a5,a5,a3
	li	a4,16384
	li	a3,32768
	addi	a3,a3,-16
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	sh	a5,2(a1)
	lh	a5,4(a0)
	addi	a4,a5,-16
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L6
	li	a5,-1024
	bgt	a4,zero,.L7
	li	a5,0
.L7:
	li	a4,-4096
	add	a5,a5,a4
	li	a4,-32768
	bge	a5,a4,.L8
	li	a5,-32768
.L8:
	li	a4,12288
	addi	a4,a4,819
	mul	a5,a5,a4
	li	a4,16384
	li	a3,32768
	addi	a3,a3,-16
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	sh	a5,4(a1)
	lh	a5,6(a0)
	addi	a4,a5,-16
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L9
	li	a5,-1024
	bgt	a4,zero,.L10
	li	a5,0
.L10:
	li	a4,4096
	addi	a4,a4,1024
	add	a5,a5,a4
	li	a4,32768
	addi	a3,a4,-2
	ble	a5,a3,.L11
	addi	a5,a4,-1
.L11:
	li	a4,12288
	addi	a4,a4,819
	mul	a5,a5,a4
	li	a4,16384
	li	a3,32768
	addi	a3,a3,-8
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	sh	a5,6(a1)
	lh	a5,8(a0)
	addi	a4,a5,-8
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L12
	li	a5,-1024
	bgt	a4,zero,.L13
	li	a5,0
.L13:
	addi	a5,a5,-188
	li	a4,-32768
	bge	a5,a4,.L14
	li	a5,-32768
.L14:
	li	a4,20480
	addi	a4,a4,-1257
	mul	a5,a5,a4
	li	a4,16384
	li	a3,65536
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	li	a4,32768
	add	a2,a5,a4
	bltu	a2,a3,.L15
	addi	a4,a4,-1
	bgt	a5,zero,.L16
	li	a4,-32768
.L16:
	sh	a4,8(a1)
	lh	a5,10(a0)
	li	a3,32768
	addi	a3,a3,-8
	addi	a4,a5,-8
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L17
	li	a5,-1024
	bgt	a4,zero,.L18
	li	a5,0
.L18:
	li	a4,4096
	addi	a4,a4,-512
	add	a5,a5,a4
	li	a4,32768
	addi	a3,a4,-2
	ble	a5,a3,.L19
	addi	a5,a4,-1
.L19:
	li	a4,16384
	addi	a3,a4,1092
	mul	a5,a5,a3
	li	a3,65536
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	li	a4,32768
	add	a2,a5,a4
	blt	a2,a3,.L20
	addi	a4,a4,-1
	bgt	a5,zero,.L21
	li	a4,-32768
.L21:
	sh	a4,10(a1)
	lh	a5,12(a0)
	li	a3,32768
	addi	a3,a3,-4
	addi	a4,a5,-4
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L22
	li	a5,-1024
	bgt	a4,zero,.L23
	li	a5,0
.L23:
	li	a4,32768
	addi	a5,a5,682
	addi	a3,a4,-2
	ble	a5,a3,.L24
	addi	a5,a4,-1
.L24:
	li	a4,32768
	addi	a3,a4,-1314
	mul	a5,a5,a3
	li	a3,16384
	add	a5,a5,a3
	srai	a5,a5,15
	slli	a5,a5,1
	add	a2,a5,a4
	li	a3,65536
	bltu	a2,a3,.L25
	addi	a4,a4,-1
	bgt	a5,zero,.L26
	li	a4,-32768
.L26:
	sh	a4,12(a1)
	lh	a5,14(a0)
	li	a3,32768
	addi	a3,a3,-4
	addi	a4,a5,-4
	add	a5,a5,a3
	li	a3,65536
	bltu	a5,a3,.L27
	li	a5,-1024
	bgt	a4,zero,.L28
	li	a5,0
.L28:
	li	a4,4096
	addi	a4,a4,-1808
	add	a5,a5,a4
	li	a4,32768
	addi	a3,a4,-2
	ble	a5,a3,.L29
	addi	a5,a4,-1
.L29:
	li	a4,28672
	addi	a4,a4,1036
	mul	a5,a5,a4
	li	a4,16384
	li	a3,65536
	add	a5,a5,a4
	srai	a5,a5,15
	slli	a5,a5,1
	li	a4,32768
	add	a2,a5,a4
	bltu	a2,a3,.L30
	addi	a4,a4,-1
	bgt	a5,zero,.L31
	li	a4,-32768
.L31:
	sh	a4,14(a1)
	ret
.L2:
	slli	a4,a5,10
	slli	a4,a4,16
	srai	a4,a4,16
	j	.L3
.L4:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L5
.L6:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L7
.L9:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L10
.L12:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L13
.L15:
	slli	a4,a5,16
	srai	a4,a4,16
	j	.L16
.L17:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L18
.L20:
	slli	a4,a5,16
	srai	a4,a4,16
	j	.L21
.L22:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L23
.L25:
	slli	a4,a5,16
	srai	a4,a4,16
	j	.L26
.L27:
	slli	a5,a4,10
	slli	a5,a5,16
	srai	a5,a5,16
	j	.L28
.L30:
	slli	a4,a5,16
	srai	a4,a4,16
	j	.L31
	.size	Decoding_of_the_coded_Log_Area_Ratios, .-Decoding_of_the_coded_Log_Area_Ratios
	.section	.text.Coefficients_0_12,"ax",@progbits
	.align	2
	.type	Coefficients_0_12, @function
Coefficients_0_12:
	li	a4,0
	li	t1,16
.L45:
	add	a7,a0,a4
	add	a5,a1,a4
	lh	a5,0(a5)
	lh	a3,0(a7)
	add	a6,a2,a4
	srai	a5,a5,2
	srai	a3,a3,2
	add	a5,a5,a3
	sh	a5,0(a6)
	lh	a3,0(a7)
	addi	a4,a4,2
	srai	a3,a3,1
	add	a5,a5,a3
	sh	a5,0(a6)
	bne	a4,t1,.L45
	ret
	.size	Coefficients_0_12, .-Coefficients_0_12
	.section	.text.Coefficients_13_26,"ax",@progbits
	.align	2
	.type	Coefficients_13_26, @function
Coefficients_13_26:
	li	a5,0
	li	a6,16
.L48:
	add	a4,a0,a5
	add	a3,a1,a5
	lh	a4,0(a4)
	lh	a3,0(a3)
	add	a7,a2,a5
	srai	a4,a4,1
	srai	a3,a3,1
	add	a4,a4,a3
	sh	a4,0(a7)
	addi	a5,a5,2
	bne	a5,a6,.L48
	ret
	.size	Coefficients_13_26, .-Coefficients_13_26
	.section	.text.Coefficients_27_39,"ax",@progbits
	.align	2
	.type	Coefficients_27_39, @function
Coefficients_27_39:
	li	a4,0
	li	t1,16
.L51:
	add	a7,a1,a4
	add	a5,a0,a4
	lh	a5,0(a5)
	lh	a3,0(a7)
	add	a6,a2,a4
	srai	a5,a5,2
	srai	a3,a3,2
	add	a5,a5,a3
	sh	a5,0(a6)
	lh	a3,0(a7)
	addi	a4,a4,2
	srai	a3,a3,1
	add	a5,a5,a3
	sh	a5,0(a6)
	bne	a4,t1,.L51
	ret
	.size	Coefficients_27_39, .-Coefficients_27_39
	.section	.text.LARp_to_rp,"ax",@progbits
	.align	2
	.type	LARp_to_rp, @function
LARp_to_rp:
	addi	sp,sp,-16
	li	a7,12288
	sw	s0,12(sp)
	li	a3,20480
	li	a2,57344
	li	a1,32768
	li	a6,24576
	li	s0,-32768
	li	t1,-12288
	sw	s1,8(sp)
	sw	s2,4(sp)
	addi	t0,a7,-1230
	sw	s3,0(sp)
	addi	s1,a0,16
	addi	a3,a3,-411
	addi	a2,a2,1536
	li	t2,65536
	addi	a1,a1,-1
	addi	a6,a6,1536
	addi	a7,a7,-1229
	addi	s2,s0,1
	addi	t1,t1,1229
.L62:
	lh	a5,0(a0)
	bge	a5,zero,.L54
	beq	a5,s0,.L63
	neg	a4,a5
	slli	a4,a4,16
	srli	a4,a4,16
	bgtu	a4,t0,.L56
	slli	a5,a4,1
.L68:
	neg	a5,a5
.L69:
	slli	a5,a5,16
	srai	a5,a5,16
.L57:
	sh	a5,0(a0)
.L58:
	addi	a0,a0,2
	bne	s1,a0,.L62
	lw	s0,12(sp)
	lw	s1,8(sp)
	lw	s2,4(sp)
	lw	s3,0(sp)
	addi	sp,sp,16
	jr	ra
.L56:
	slli	s3,a4,16
	srai	s3,s3,16
	add	a5,a5,t1
	bleu	a4,a3,.L69
.L55:
	srai	a4,s3,2
	add	s3,a4,a2
	mv	a5,s2
	bge	s3,t2,.L57
	add	a5,a4,a6
	j	.L68
.L63:
	mv	s3,a1
	j	.L55
.L54:
	bgt	a5,t0,.L59
	slli	a5,a5,1
.L70:
	slli	a4,a5,16
	srai	a4,a4,16
.L60:
	sh	a4,0(a0)
	j	.L58
.L59:
	bgt	a5,a3,.L61
	add	a5,a5,a7
	j	.L70
.L61:
	srai	a5,a5,2
	add	s3,a5,a2
	mv	a4,a1
	bge	s3,t2,.L60
	add	a5,a5,a6
	j	.L70
	.size	LARp_to_rp, .-LARp_to_rp
	.section	.text.Short_term_analysis_filtering,"ax",@progbits
	.align	2
	.type	Short_term_analysis_filtering, @function
Short_term_analysis_filtering:
	addi	sp,sp,-32
	slli	a2,a2,1
	li	t1,32768
	sw	s0,28(sp)
	sw	s1,24(sp)
	sw	s2,20(sp)
	sw	s3,16(sp)
	sw	s4,12(sp)
	add	a2,a3,a2
	addi	s2,a0,588
	li	t2,16384
	li	s0,65536
	addi	s1,t1,-1
.L72:
	bne	a3,a2,.L78
	lw	s0,28(sp)
	lw	s1,24(sp)
	lw	s2,20(sp)
	lw	s3,16(sp)
	lw	s4,12(sp)
	addi	sp,sp,32
	jr	ra
.L78:
	lh	s3,0(a3)
	addi	a7,a0,572
	mv	t0,a1
	mv	a6,s3
.L77:
	lh	a5,0(t0)
	lh	s4,0(a7)
	sh	s3,0(a7)
	mul	a4,a5,a6
	add	a4,a4,t2
	srai	a4,a4,15
	slli	a4,a4,16
	srai	a4,a4,16
	add	a4,a4,s4
	add	s3,a4,t1
	bltu	s3,s0,.L73
	mv	s3,s1
	bgt	a4,zero,.L74
	li	s3,-32768
.L74:
	mul	a5,a5,s4
	add	a5,a5,t2
	srai	a5,a5,15
	slli	a5,a5,16
	srai	a5,a5,16
	add	a5,a5,a6
	add	a4,a5,t1
	bltu	a4,s0,.L75
	mv	a6,s1
	bgt	a5,zero,.L76
	li	a6,-32768
.L76:
	addi	a7,a7,2
	addi	t0,t0,2
	bne	s2,a7,.L77
	sh	a6,0(a3)
	addi	a3,a3,2
	j	.L72
.L73:
	slli	s3,a4,16
	srai	s3,s3,16
	j	.L74
.L75:
	slli	a6,a5,16
	srai	a6,a6,16
	j	.L76
	.size	Short_term_analysis_filtering, .-Short_term_analysis_filtering
	.section	.text.Short_term_synthesis_filtering,"ax",@progbits
	.align	2
	.type	Short_term_synthesis_filtering, @function
Short_term_synthesis_filtering:
	addi	sp,sp,-48
	sw	s2,36(sp)
	li	s2,32768
	sw	s0,44(sp)
	sw	s1,40(sp)
	sw	s4,28(sp)
	sw	s5,24(sp)
	sw	s6,20(sp)
	sw	s7,16(sp)
	sw	s3,32(sp)
	sw	s8,12(sp)
	slli	a2,a2,1
	li	t0,0
	addi	s5,a0,622
	li	s0,-32768
	li	s4,16384
	addi	s1,s2,-1
	addi	s6,s2,-2
	li	s7,65536
.L93:
	add	a5,a3,t0
	lh	a5,0(a5)
	addi	t2,a0,638
	addi	s3,a1,14
.L84:
	bne	s5,t2,.L92
	add	a6,a4,t0
	sh	a5,624(a0)
	sh	a5,0(a6)
	addi	t0,t0,2
	bne	a2,t0,.L93
	lw	s0,44(sp)
	lw	s1,40(sp)
	lw	s2,36(sp)
	lw	s3,32(sp)
	lw	s4,28(sp)
	lw	s5,24(sp)
	lw	s6,20(sp)
	lw	s7,16(sp)
	lw	s8,12(sp)
	addi	sp,sp,48
	jr	ra
.L92:
	lh	s8,0(s3)
	lh	t1,0(t2)
	bne	s8,s0,.L85
	mv	a7,s1
	beq	t1,s0,.L86
.L85:
	mul	a7,s8,t1
	add	a7,a7,s4
	srai	a7,a7,15
	slli	a7,a7,16
	srai	a7,a7,16
.L86:
	sub	a5,a5,a7
	bgt	a5,s6,.L95
	mv	a7,a5
	bge	a5,s0,.L88
	li	a7,-32768
.L88:
	slli	a7,a7,16
	srai	a7,a7,16
	bne	s8,s0,.L87
	mv	a6,s1
	ble	a5,s8,.L89
.L87:
	mul	a6,s8,a7
	mv	s8,a7
	add	a6,a6,s4
	srai	a6,a6,15
	slli	a6,a6,16
	srai	a6,a6,16
.L89:
	add	a6,t1,a6
	add	a5,a6,s2
	bltu	a5,s7,.L90
	mv	a5,s1
	bgt	a6,zero,.L91
	li	a5,-32768
.L91:
	sh	a5,2(t2)
	addi	s3,s3,-2
	addi	t2,t2,-2
	mv	a5,s8
	j	.L84
.L95:
	mv	a7,s1
	j	.L87
.L90:
	slli	a5,a6,16
	srai	a5,a5,16
	j	.L91
	.size	Short_term_synthesis_filtering, .-Short_term_synthesis_filtering
	.section	.text.Gsm_Short_Term_Analysis_Filter,"ax",@progbits
	.align	2
	.globl	Gsm_Short_Term_Analysis_Filter
	.type	Gsm_Short_Term_Analysis_Filter, @function
Gsm_Short_Term_Analysis_Filter:
	addi	sp,sp,-48
	sw	s2,32(sp)
	mv	s2,a0
	sw	s0,40(sp)
	lh	s0,620(s2)
	sw	s1,36(sp)
	mv	a0,a1
	slli	s1,s0,4
	addi	s1,s1,588
	xori	s0,s0,1
	add	s1,s2,s1
	sh	s0,620(s2)
	slli	s0,s0,4
	mv	a1,s1
	addi	s0,s0,588
	sw	ra,44(sp)
	add	s0,s2,s0
	sw	s3,28(sp)
	mv	s3,a2
	call	Decoding_of_the_coded_Log_Area_Ratios
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_0_12
	mv	a0,sp
	call	LARp_to_rp
	mv	a3,s3
	li	a2,13
	mv	a1,sp
	mv	a0,s2
	call	Short_term_analysis_filtering
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_13_26
	mv	a0,sp
	call	LARp_to_rp
	addi	a3,s3,26
	li	a2,14
	mv	a1,sp
	mv	a0,s2
	call	Short_term_analysis_filtering
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_27_39
	mv	a0,sp
	call	LARp_to_rp
	addi	a3,s3,54
	li	a2,13
	mv	a1,sp
	mv	a0,s2
	call	Short_term_analysis_filtering
	li	a5,0
	li	a4,16
.L101:
	add	a2,s1,a5
	lhu	a2,0(a2)
	add	a3,sp,a5
	addi	a5,a5,2
	sh	a2,0(a3)
	bne	a5,a4,.L101
	mv	a0,sp
	call	LARp_to_rp
	addi	a3,s3,80
	mv	a1,sp
	mv	a0,s2
	li	a2,120
	call	Short_term_analysis_filtering
	lw	ra,44(sp)
	lw	s0,40(sp)
	lw	s1,36(sp)
	lw	s2,32(sp)
	lw	s3,28(sp)
	addi	sp,sp,48
	jr	ra
	.size	Gsm_Short_Term_Analysis_Filter, .-Gsm_Short_Term_Analysis_Filter
	.section	.text.Gsm_Short_Term_Synthesis_Filter,"ax",@progbits
	.align	2
	.globl	Gsm_Short_Term_Synthesis_Filter
	.type	Gsm_Short_Term_Synthesis_Filter, @function
Gsm_Short_Term_Synthesis_Filter:
	addi	sp,sp,-48
	sw	s2,32(sp)
	mv	s2,a0
	sw	s0,40(sp)
	lh	s0,620(s2)
	sw	s1,36(sp)
	mv	a0,a1
	slli	s1,s0,4
	addi	s1,s1,588
	xori	s0,s0,1
	add	s1,s2,s1
	sh	s0,620(s2)
	slli	s0,s0,4
	mv	a1,s1
	addi	s0,s0,588
	sw	ra,44(sp)
	add	s0,s2,s0
	sw	s3,28(sp)
	sw	s4,24(sp)
	mv	s3,a2
	mv	s4,a3
	call	Decoding_of_the_coded_Log_Area_Ratios
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_0_12
	mv	a0,sp
	call	LARp_to_rp
	mv	a4,s4
	mv	a3,s3
	li	a2,13
	mv	a1,sp
	mv	a0,s2
	call	Short_term_synthesis_filtering
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_13_26
	mv	a0,sp
	call	LARp_to_rp
	addi	a4,s4,26
	addi	a3,s3,26
	li	a2,14
	mv	a1,sp
	mv	a0,s2
	call	Short_term_synthesis_filtering
	mv	a2,sp
	mv	a1,s1
	mv	a0,s0
	call	Coefficients_27_39
	mv	a0,sp
	call	LARp_to_rp
	addi	a4,s4,54
	addi	a3,s3,54
	li	a2,13
	mv	a1,sp
	mv	a0,s2
	call	Short_term_synthesis_filtering
	li	a5,0
	li	a4,16
.L105:
	add	a2,s1,a5
	lhu	a2,0(a2)
	add	a3,sp,a5
	addi	a5,a5,2
	sh	a2,0(a3)
	bne	a5,a4,.L105
	mv	a0,sp
	call	LARp_to_rp
	addi	a4,s4,80
	addi	a3,s3,80
	mv	a1,sp
	mv	a0,s2
	li	a2,120
	call	Short_term_synthesis_filtering
	lw	ra,44(sp)
	lw	s0,40(sp)
	lw	s1,36(sp)
	lw	s2,32(sp)
	lw	s3,28(sp)
	lw	s4,24(sp)
	addi	sp,sp,48
	jr	ra
	.size	Gsm_Short_Term_Synthesis_Filter, .-Gsm_Short_Term_Synthesis_Filter
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
