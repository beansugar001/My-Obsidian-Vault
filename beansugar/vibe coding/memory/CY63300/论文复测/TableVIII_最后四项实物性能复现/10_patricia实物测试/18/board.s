	.file	"18.c"
	.option nopic
	.text
	.section	.text.startup,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	addi	sp,sp,-64
	li	a5,-1
	li	a4,1
	lui a3,%hi(g_pool_used)
	sw a4,%lo(g_pool_used)(a3)
	sw	s0,60(sp)
	lui a4,%hi(g_pool)
	sw a5,%lo(g_pool)(a4)
	lui a4,%hi(g_pool+4)
	sw a5,%lo(g_pool+4)(a4)
	sw	s1,56(sp)
	sw	s2,52(sp)
	sw	s3,48(sp)
	sw	s4,44(sp)
	sw	s5,40(sp)
	sw	s6,36(sp)
	sw	s7,32(sp)
	sw	s8,28(sp)
	sw	s9,24(sp)
	sw	s10,20(sp)
	sw	s11,16(sp)
	lui a5,%hi(g_pool+8)
	sw zero,%lo(g_pool+8)(a5)
	lui a5,%hi(g_pool+12)
	sw zero,%lo(g_pool+12)(a5)
	li	a6,0
	lla	t1,ROUTES+12
	lla	s2,ROUTES
	lla	t6,ROUTES+240
	li	t5,1
	li	s0,0
	li	t4,0
	li	a0,1
	li	s1,1
	lui a1,%hi(g_pool)
	addi a1,a1,%lo(g_pool)
	li	t2,1
	li	t0,31
	li	t3,255
	li	a7,-1
	beq	a6,zero,.L25
.L45:
	sub	a6,t0,a6
	li	a3,31
	li	a5,0
	j	.L5
.L3:
	mv	a5,a2
	beq	a3,a6,.L2
.L5:
	srl	a4,s0,a3
	andi	a4,a4,1
	slli	a5,a5,2
	add	a5,a5,a4
	slli	a5,a5,2
	add	a5,a1,a5
	lw	a2,0(a5)
	slli	a4,a0,4
	add	a4,a1,a4
	addi	a3,a3,-1
	bge	a2,zero,.L3
	bgtu	a0,t3,.L26
	sw	a7,0(a4)
	sw	a7,4(a4)
	mv	a2,a0
	sw	a0,0(a5)
	sw	zero,8(a4)
	sw	zero,12(a4)
	addi	a0,a0,1
	li	t4,1
	mv	a5,a2
	bne	a3,a6,.L5
.L2:
	slli	a2,a2,4
	add	a2,a1,a2
	sw	t2,8(a2)
	sw	t5,12(a2)
.L4:
	beq	t1,t6,.L6
.L46:
	lw	a6,4(t1)
	lw	s0,0(t1)
	lw	t5,8(t1)
	addi	t1,t1,12
	bne	a6,zero,.L45
.L25:
	li	a2,0
	slli	a2,a2,4
	add	a2,a1,a2
	sw	t2,8(a2)
	sw	t5,12(a2)
	j	.L4
.L26:
	li	s1,0
	bne	t1,t6,.L46
.L6:
	beq	t4,zero,.L8
	lui a5,%hi(g_pool_used)
	sw a0,%lo(g_pool_used)(a5)
.L8:
	li	a5,32894976
	addi	a5,a5,1524
	sw	a5,8(sp)
	li	a5,-837480448
	li	s9,167837696
	li	s4,65536
	li	s3,16777216
	addi	a5,a5,1360
	addi	s9,s9,512
	lui s7,%hi(g_queries+2000)
	addi s7,s7,%lo(g_queries+2000)
	lui s10,%hi(cycles)
	addi s10,s10,%lo(cycles)
	lui s11,%hi(hash)
	addi s11,s11,%lo(hash)
	lui s6,%hi(g_results+2000)
	addi s6,s6,%lo(g_results+2000)
	li	s5,19
	li	s8,499
	addi	s4,s4,257
	li	a0,-1
	li	t4,32
	addi	s3,s3,403
	sw	a5,12(sp)
.L9:
	lui t6,%hi(g_queries)
	addi t6,t6,%lo(g_queries)
	li	a5,0
	mv	a3,s9
	mv	a4,t6
	bleu	a5,s5,.L47
.L10:
	sw	a3,0(a4)
	beq	a5,s8,.L48
.L11:
	addi	a5,a5,1
	addi	a4,a4,4
	add	a3,a3,s4
	bgtu	a5,s5,.L10
.L47:
	slli	a2,a5,1
	add	a2,a2,a5
	slli	a2,a2,2
	add	a2,s2,a2
	lw	a2,0(a2)
	sw	a2,0(a4)
	j	.L11
.L48:
 #APP
# 9 "common.h" 1
	rdcycle t2
# 0 "" 2
 #NO_APP
	lui t3,%hi(g_results)
	addi t3,t3,%lo(g_results)
	mv	t0,t3
	lui t5,%hi(g_queries)
	addi t5,t5,%lo(g_queries)
.L15:
	lw	a6,0(t5)
	li	a2,31
	li	a7,0
	li	a5,0
.L14:
	slli	a3,a5,2
	srl	a4,a6,a2
	slli	a5,a5,4
	andi	a4,a4,1
	add	a5,a1,a5
	add	a4,a3,a4
	lw	a3,8(a5)
	slli	a4,a4,2
	add	a4,a1,a4
	beq	a3,zero,.L12
	lw	a7,12(a5)
.L12:
	beq	a2,a0,.L13
	lw	a5,0(a4)
	addi	a2,a2,-1
	bge	a5,zero,.L14
.L13:
	sw	a7,0(t0)
	addi	t5,t5,4
	addi	t0,t0,4
	bne	s7,t5,.L15
 #APP
# 9 "common.h" 1
	rdcycle a4
# 0 "" 2
 #NO_APP
	lw	a5,0(s10)
	lw	t0,0(s11)
	sub	a5,a5,t2
	add	a5,a5,a4
	lui a4,%hi(cycles)
	sw a5,%lo(cycles)(a4)
.L22:
	lw	t2,0(t3)
	lw	t5,0(t6)
	mv	a5,s2
	li	a3,0
	li	a6,0
	li	a7,0
	li	a2,0
	j	.L20
.L49:
	lw	s0,0(a5)
	xor	s0,t5,s0
	and	a4,a4,s0
	beq	a4,zero,.L16
.L17:
	addi	a5,a5,12
	beq	a5,t1,.L19
.L50:
	lw	a3,4(a5)
.L20:
	sub	a4,t4,a3
	sll	a4,a0,a4
	bne	a3,zero,.L49
.L16:
	beq	a2,zero,.L18
	bltu	a3,a7,.L17
.L18:
	lw	a6,8(a5)
	addi	a5,a5,12
	mv	a7,a3
	li	a2,1
	bne	a5,t1,.L50
.L19:
	sub	a6,t2,a6
	seqz	a6,a6
	neg	a6,a6
	xor	t0,t2,t0
	addi	t3,t3,4
	and	s1,s1,a6
	mul	t0,t0,s3
	addi	t6,t6,4
	bne	s6,t3,.L22
	lui a5,%hi(hash)
	sw t0,%lo(hash)(a5)
	lw	a5,8(sp)
	add	s9,s9,a5
	lw	a5,12(sp)
	bne	s9,a5,.L9
	lui a5,%hi(ok)
	sw s1,%lo(ok)(a5)
	li	a5,536932352
	sw	t0,8(a5)
	lw	a4,0(s10)
	lui a3,%hi(ok)
	addi a3,a3,%lo(ok)
	lw	s0,60(sp)
	sw	a4,12(a5)
	lw	a4,0(a3)
	lw	s1,56(sp)
	lw	s2,52(sp)
	sw	a4,20(a5)
	li	a4,1413627904
	addi	a4,a4,-2030
	sw	a4,0(a5)
	lw	a0,0(a3)
	lw	s3,48(sp)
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
	.size	main, .-main
	.local	g_results
	.comm	g_results,2000,4
	.local	g_queries
	.comm	g_queries,2000,4
	.section	.rodata
	.align	2
	.type	ROUTES, @object
	.size	ROUTES, 240
ROUTES:
	.word	0
	.word	0
	.word	1
	.word	167772160
	.word	8
	.word	2
	.word	167837696
	.word	16
	.word	3
	.word	167838208
	.word	24
	.word	4
	.word	167838213
	.word	32
	.word	5
	.word	167903232
	.word	16
	.word	6
	.word	-1408237568
	.word	12
	.word	7
	.word	-1408233472
	.word	20
	.word	8
	.word	-1062731776
	.word	16
	.word	9
	.word	-1062731520
	.word	24
	.word	10
	.word	-1062731392
	.word	25
	.word	11
	.word	-1062731264
	.word	24
	.word	12
	.word	134744064
	.word	24
	.word	13
	.word	134744072
	.word	32
	.word	14
	.word	16843008
	.word	24
	.word	15
	.word	1681915904
	.word	10
	.word	16
	.word	-971898880
	.word	15
	.word	17
	.word	-889163520
	.word	24
	.word	18
	.word	-536870912
	.word	4
	.word	19
	.word	-268435456
	.word	4
	.word	20
	.local	g_pool_used
	.comm	g_pool_used,4,4
	.local	g_pool
	.comm	g_pool,4096,4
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
