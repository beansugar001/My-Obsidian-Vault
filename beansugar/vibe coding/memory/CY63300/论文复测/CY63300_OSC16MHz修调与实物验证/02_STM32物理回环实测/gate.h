#include "osc.h"
#define CPU_HZ 72000000u
#define GATE_TICKS (CPU_HZ/10u)
#define PART (GATE_TICKS/10u)
typedef struct { unsigned edges[10], elapsed, maxgap, raw, status; } Gate;
unsigned evaluate(Gate *g);
unsigned sample14(Gate *g);
typedef struct {
    int (*read_codes)(unsigned *,unsigned *);
    int (*volatile_codes)(unsigned,unsigned);
    void (*wait_ms)(unsigned);
    /* The provider must own the oscillator /128 measurement mode,
       release DATA to input and synchronously call capture() once.
       It must leave that mode on both success and error. */
    int (*window128)(unsigned (*capture)(Gate *),Gate *);
} CalibrationPort;
typedef struct {unsigned cap,fine,hz,state;} Record;
extern Record trace16[163];
extern unsigned used16;
int temporary16(const CalibrationPort *,Result *);
