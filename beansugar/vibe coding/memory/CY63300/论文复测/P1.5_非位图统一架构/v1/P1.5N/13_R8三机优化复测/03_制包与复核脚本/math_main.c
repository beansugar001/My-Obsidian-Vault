int main(void)
{
    volatile uint32_t *trace = (volatile uint32_t *)0x2000d000u;
    for (unsigned r = 0; r < ROUNDS; ++r) {
        uint32_t start = tick();
        for (unsigned i = 0; i < GROUPS; ++i) {
            uint32_t n = r * 10000 + i;
            for (unsigned j = 0; j < 6; ++j) {
                uint32_t x = (n * 37 + j) & 65535u;
                uint32_t y = bm_isqrt(x);
                mix(y);
                if (y * y > x || (y + 1) * (y + 1) <= x) ok = 0;
            }
            for (unsigned j = 0; j < 3; ++j) {
                uint32_t deg = (n + j) % 360;
                uint32_t rad = ANGLE_EXPRESSION;
                mix(rad);
                if (rad > 411000) ok = 0;
            }
            int32_t root = bm_cubic_root_q8(-3, 1, -3, (4 + (n & 1)) * 256);
            mix(root);
            if (root < 767 || root > 769) ok = 0;
        }
        uint32_t end = tick();
        cycles += end - start;
        trace[3*r] = start;
        trace[3*r+1] = end;
        trace[3*r+2] = hash;
        IO[4] = r+1;
    }
    IO[6] = GROUPS;
    return finish();
}
