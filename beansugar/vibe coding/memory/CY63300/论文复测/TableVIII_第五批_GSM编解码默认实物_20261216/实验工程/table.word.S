	.file	"table.c"
	.option nopic
	.text
	.globl	gsm_FAC
	.section	.data.gsm_FAC,"aw"
	.align	2
	.type	gsm_FAC, @object
	.size	gsm_FAC, 16
gsm_FAC:
	.half	18431
	.half	20479
	.half	22527
	.half	24575
	.half	26623
	.half	28671
	.half	30719
	.half	32767
	.globl	gsm_NRFAC
	.section	.data.gsm_NRFAC,"aw"
	.align	2
	.type	gsm_NRFAC, @object
	.size	gsm_NRFAC, 16
gsm_NRFAC:
	.half	29128
	.half	26215
	.half	23832
	.half	21846
	.half	20165
	.half	18725
	.half	17476
	.half	16384
	.globl	gsm_H
	.section	.data.gsm_H,"aw"
	.align	2
	.type	gsm_H, @object
	.size	gsm_H, 22
gsm_H:
	.half	-134
	.half	-374
	.half	0
	.half	2054
	.half	5741
	.half	8192
	.half	5741
	.half	2054
	.half	0
	.half	-374
	.half	-134
	.globl	gsm_QLB
	.section	.data.gsm_QLB,"aw"
	.align	2
	.type	gsm_QLB, @object
	.size	gsm_QLB, 8
gsm_QLB:
	.half	3277
	.half	11469
	.half	21299
	.half	32767
	.globl	gsm_DLB
	.section	.data.gsm_DLB,"aw"
	.align	2
	.type	gsm_DLB, @object
	.size	gsm_DLB, 8
gsm_DLB:
	.half	6554
	.half	16384
	.half	26214
	.half	32767
	.globl	gsm_INVA
	.section	.data.gsm_INVA,"aw"
	.align	2
	.type	gsm_INVA, @object
	.size	gsm_INVA, 16
gsm_INVA:
	.half	13107
	.half	13107
	.half	13107
	.half	13107
	.half	19223
	.half	17476
	.half	31454
	.half	29708
	.globl	gsm_MAC
	.section	.data.gsm_MAC,"aw"
	.align	2
	.type	gsm_MAC, @object
	.size	gsm_MAC, 16
gsm_MAC:
	.half	31
	.half	31
	.half	15
	.half	15
	.half	7
	.half	7
	.half	3
	.half	3
	.globl	gsm_MIC
	.section	.data.gsm_MIC,"aw"
	.align	2
	.type	gsm_MIC, @object
	.size	gsm_MIC, 16
gsm_MIC:
	.half	-32
	.half	-32
	.half	-16
	.half	-16
	.half	-8
	.half	-8
	.half	-4
	.half	-4
	.globl	gsm_B
	.section	.data.gsm_B,"aw"
	.align	2
	.type	gsm_B, @object
	.size	gsm_B, 16
gsm_B:
	.half	0
	.half	0
	.half	2048
	.half	-2560
	.half	94
	.half	-1792
	.half	-341
	.half	-1144
	.globl	gsm_A
	.section	.data.gsm_A,"aw"
	.align	2
	.type	gsm_A, @object
	.size	gsm_A, 16
gsm_A:
	.half	20480
	.half	20480
	.half	20480
	.half	20480
	.half	13964
	.half	15360
	.half	8534
	.half	9036
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC, 64-bit) 8.3.0"
