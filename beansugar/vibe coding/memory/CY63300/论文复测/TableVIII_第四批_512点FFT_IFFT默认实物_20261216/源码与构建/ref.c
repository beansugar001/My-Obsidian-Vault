#include <stdio.h>
#define FFT_ONLY_CASE 4
#include "fft512_vectors.h"
#include "fft512_v3_opt.h"
#include <fcntl.h>
#include <io.h>
int main(){_setmode(_fileno(stdout),_O_BINARY);int32_t a[512],b[512];for(int j=0;j<2;j++){for(int i=0;i<512;i++){a[i]=j?FFT_C4_IFFT_IN_RE[i]:FFT_C4_RE_IN[i];b[i]=j?FFT_C4_IFFT_IN_IM[i]:FFT_C4_IM_IN[i];}
fft512_v3_opt(a,b,j);fwrite(a,4,512,stdout);fwrite(b,4,512,stdout);}}