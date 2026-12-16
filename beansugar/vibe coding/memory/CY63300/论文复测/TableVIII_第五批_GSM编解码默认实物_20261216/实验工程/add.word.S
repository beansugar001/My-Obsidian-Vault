	.file	"add.c"
	.option nopic
	.text
	.section	.text.gsm_add,"ax",@progbits
	.align	2
	.globl	gsm_add
	.type	gsm_add, @function
gsm_add:
	add	a0,a0,a1
	li	a5,-32768
	blt	a0,a5,.L4
	li	a5,32768
	blt	a0,a5,.L3
	addi	a0,a5,-1
.L3:
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L4:
	li	a0,-32768
	ret
	.size	gsm_add, .-gsm_add
	.section	.text.gsm_sub,"ax",@progbits
	.align	2
	.globl	gsm_sub
	.type	gsm_sub, @function
gsm_sub:
	sub	a0,a0,a1
	li	a5,-32768
	blt	a0,a5,.L8
	li	a5,32768
	blt	a0,a5,.L7
	addi	a0,a5,-1
.L7:
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L8:
	li	a0,-32768
	ret
	.size	gsm_sub, .-gsm_sub
	.section	.text.gsm_mult,"ax",@progbits
	.align	2
	.globl	gsm_mult
	.type	gsm_mult, @function
gsm_mult:
	li	a5,-32768
	bne	a0,a5,.L10
	beq	a1,a0,.L12
.L10:
	mul	a0,a0,a1
	srai	a0,a0,15
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L12:
	li	a0,32768
	addi	a0,a0,-1
	ret
	.size	gsm_mult, .-gsm_mult
	.section	.text.gsm_mult_r,"ax",@progbits
	.align	2
	.globl	gsm_mult_r
	.type	gsm_mult_r, @function
gsm_mult_r:
	li	a5,-32768
	bne	a1,a5,.L14
	beq	a0,a1,.L16
.L14:
	mul	a0,a0,a1
	li	a1,16384
	add	a0,a0,a1
	srai	a0,a0,15
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L16:
	li	a0,32768
	addi	a0,a0,-1
	ret
	.size	gsm_mult_r, .-gsm_mult_r
	.section	.text.gsm_abs,"ax",@progbits
	.align	2
	.globl	gsm_abs
	.type	gsm_abs, @function
gsm_abs:
	bge	a0,zero,.L18
	li	a5,-32768
	beq	a0,a5,.L19
	neg	a0,a0
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L19:
	li	a0,32768
	addi	a0,a0,-1
.L18:
	ret
	.size	gsm_abs, .-gsm_abs
	.section	.text.gsm_L_mult,"ax",@progbits
	.align	2
	.globl	gsm_L_mult
	.type	gsm_L_mult, @function
gsm_L_mult:
	mul	a0,a0,a1
	slli	a0,a0,1
	ret
	.size	gsm_L_mult, .-gsm_L_mult
	.section	.text.gsm_L_add,"ax",@progbits
	.align	2
	.globl	gsm_L_add
	.type	gsm_L_add, @function
gsm_L_add:
	bge	a0,zero,.L22
	blt	a1,zero,.L23
.L25:
	add	a0,a0,a1
	ret
.L23:
	li	a4,-2
	sub	a1,a4,a1
	li	a5,-2147483648
	sub	a1,a1,a0
	xori	a5,a5,-2
	li	a0,-2147483648
	bgtu	a1,a5,.L21
	sub	a0,a4,a1
	ret
.L22:
	ble	a1,zero,.L25
	add	a0,a0,a1
	bge	a0,zero,.L21
	li	a0,-2147483648
	xori	a0,a0,-1
.L21:
	ret
	.size	gsm_L_add, .-gsm_L_add
	.section	.text.gsm_L_sub,"ax",@progbits
	.align	2
	.globl	gsm_L_sub
	.type	gsm_L_sub, @function
gsm_L_sub:
	blt	a0,zero,.L29
	blt	a1,zero,.L30
.L35:
	sub	a5,a0,a1
	j	.L28
.L30:
	sub	a5,a0,a1
	li	a4,-2147483648
	addi	a5,a5,-1
	xori	a4,a4,-2
	bleu	a5,a4,.L32
	mv	a5,a4
.L32:
	addi	a5,a5,1
.L28:
	mv	a0,a5
	ret
.L29:
	ble	a1,zero,.L35
	sub	a4,a1,a0
	li	a5,-2147483648
	bgt	a4,zero,.L35
	j	.L28
	.size	gsm_L_sub, .-gsm_L_sub
	.section	.text.gsm_norm,"ax",@progbits
	.align	2
	.globl	gsm_norm
	.type	gsm_norm, @function
gsm_norm:
	mv	a5,a0
	bge	a0,zero,.L37
	li	a4,-1073741824
	li	a0,0
	ble	a5,a4,.L38
	not	a5,a5
.L37:
	li	a3,-65536
	and	a3,a5,a3
	lla	a4,bitoff
	beq	a3,zero,.L39
	li	a3,-16777216
	and	a3,a5,a3
	beq	a3,zero,.L40
	srli	a5,a5,24
	add	a5,a4,a5
addi t3,a5,0
andi t4,t3,3
slli t4,t4,3
andi t3,t3,-4
lw t5,0(t3)
srl t5,t5,t4
slli t5,t5,24
srli a0,t5,24
	addi	a0,a0,-1
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L40:
	srai	a0,a5,16
	add	a5,a4,a0
addi t3,a5,0
andi t4,t3,3
slli t4,t4,3
andi t3,t3,-4
lw t5,0(t3)
srl t5,t5,t4
slli t5,t5,24
srli a0,t5,24
	addi	a0,a0,7
	ret
.L39:
	li	a3,65536
	addi	a3,a3,-256
	and	a3,a5,a3
	beq	a3,zero,.L41
	srai	a5,a5,8
	add	a5,a4,a5
addi t3,a5,0
andi t4,t3,3
slli t4,t4,3
andi t3,t3,-4
lw t5,0(t3)
srl t5,t5,t4
slli t5,t5,24
srli a0,t5,24
	addi	a0,a0,15
	ret
.L41:
	andi	a5,a5,255
	add	a5,a4,a5
addi t3,a5,0
andi t4,t3,3
slli t4,t4,3
andi t3,t3,-4
lw t5,0(t3)
srl t5,t5,t4
slli t5,t5,24
srli a0,t5,24
	addi	a0,a0,23
.L38:
	ret
	.size	gsm_norm, .-gsm_norm
	.section	.text.gsm_L_asr,"ax",@progbits
	.align	2
	.globl	gsm_L_asr
	.type	gsm_L_asr, @function
gsm_L_asr:
	li	a4,31
	mv	a5,a0
	ble	a1,a4,.L44
	srai	a0,a0,31
	ret
.L44:
	li	a4,-31
	li	a0,0
	blt	a1,a4,.L43
	sra	a0,a5,a1
	bge	a1,zero,.L43
	neg	a1,a1
	sll	a0,a5,a1
.L43:
	ret
	.size	gsm_L_asr, .-gsm_L_asr
	.section	.text.gsm_L_asl,"ax",@progbits
	.align	2
	.globl	gsm_L_asl
	.type	gsm_L_asl, @function
gsm_L_asl:
	li	a4,31
	bgt	a1,a4,.L52
	li	a4,-31
	bge	a1,a4,.L50
	srai	a5,a0,31
.L48:
	mv	a0,a5
	ret
.L50:
	sll	a5,a0,a1
	bge	a1,zero,.L48
	neg	a1,a1
	tail	gsm_L_asr
.L52:
	li	a5,0
	j	.L48
	.size	gsm_L_asl, .-gsm_L_asl
	.section	.text.gsm_asr,"ax",@progbits
	.align	2
	.globl	gsm_asr
	.type	gsm_asr, @function
gsm_asr:
	li	a5,15
	ble	a1,a5,.L54
	srai	a0,a0,31
.L58:
	slli	a5,a0,16
	srai	a5,a5,16
.L55:
	mv	a0,a5
	ret
.L54:
	li	a4,-15
	li	a5,0
	blt	a1,a4,.L55
	sra	a5,a0,a1
	bge	a1,zero,.L55
	neg	a1,a1
	sll	a0,a0,a1
	j	.L58
	.size	gsm_asr, .-gsm_asr
	.section	.text.gsm_asl,"ax",@progbits
	.align	2
	.globl	gsm_asl
	.type	gsm_asl, @function
gsm_asl:
	li	a4,15
	bgt	a1,a4,.L63
	li	a4,-15
	bge	a1,a4,.L61
	srai	a0,a0,31
.L64:
	slli	a0,a0,16
	srai	a0,a0,16
	ret
.L61:
	bge	a1,zero,.L62
	neg	a1,a1
	tail	gsm_asr
.L62:
	sll	a0,a0,a1
	j	.L64
.L63:
	li	a0,0
	ret
	.size	gsm_asl, .-gsm_asl
	.section	.text.gsm_div,"ax",@progbits
	.align	2
	.globl	gsm_div
	.type	gsm_div, @function
gsm_div:
	beq	a0,zero,.L66
	mv	a5,a0
	li	a4,16
	li	a0,0
.L67:
	addi	a4,a4,-1
	bne	a4,zero,.L69
.L66:
	ret
.L69:
	slli	a0,a0,1
	slli	a0,a0,16
	slli	a5,a5,1
	srai	a0,a0,16
	bgt	a1,a5,.L67
	addi	a0,a0,1
	slli	a0,a0,16
	sub	a5,a5,a1
	srai	a0,a0,16
	j	.L67
	.size	gsm_div, .-gsm_div
	.section	.rodata.bitoff,"a"
	.align	2
	.type	bitoff, @object
	.size	bitoff, 256
bitoff:
	.byte	8
	.byte	7
	.byte	6
	.byte	6
	.byte	5
	.byte	5
	.byte	5
	.byte	5
	.byte	4
	.byte	4
	.byte	4
	.byte	4
	.byte	4
	.byte	4
	.byte	4
	.byte	4
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	3
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	2
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	1
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
