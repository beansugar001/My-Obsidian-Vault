#include "benchmark.h"

static const char search_text[] =
    "The quick brown fox jumps over the lazy dog. "
    "Pack my box with five dozen liquor jugs. "
    "How vexingly quick daft zebras jump! "
    "The five boxing wizards jump quickly. "
    "Sphinx of black quartz judge my vow. "
    "Two driven jocks help fax my big quiz. "
    "The jay pig fox and zebra quickly moved. "
    "Bright vixens jump dozy fowl quack. "
    "Quick zephyrs blow vexing daft Jim. "
    "A mad boxer shot a quick gloved jab to the jaw of his dizzy opponent. "
    "Jackdaws love my big sphinx of quartz. "
    "Mr Jock TV quiz PhD bags few lynx. "
    "Crazy Frederick bought many very exquisite opal jewels. "
    "We promptly judged antique ivory buckles for the next prize. "
    "A quart jar of oil mixed with zinc oxide makes a very bright paint. "
    "The quick onyx gnome jumps over the lazy dwarf. "
    "Brawny gods just flocked up to quiz and vex him. "
    "Six big devils from Japan quickly forgot how to waltz. "
    "Big July earthquakes confound zany experimental vow. "
    "Foxy parsons quiz and cajole the lovably dim wiki nerd.";

static const char *patterns[] = {
    "quick", "brown", "fox", "lazy", "dog",
    "quartz", "sphinx", "wizard", "boxing", "zebra",
    "jumps", "vexing", "daft", "liquor", "buckles",
    "antique", "ivory", "waltz", "cajole", "nerd"
};

#define NUM_PATTERNS (sizeof(patterns)/sizeof(patterns[0]))

static int boyer_moore(const char *text, int tlen, const char *pat, int plen)
{
    int skip[256];
    int i, j, k;

    for (i = 0; i < 256; i++) skip[i] = plen;
    for (i = 0; i < plen - 1; i++)
        skip[(unsigned char)pat[i]] = plen - i - 1;

    for (k = plen - 1; k < tlen; k += skip[(unsigned char)text[k]]) {
        for (j = plen - 1, i = k; j >= 0 && text[i] == pat[j]; j--)
            i--;
        if (j == -1)
            return i + 1;
    }
    return -1;
}

#define SS_ITERATIONS 200

void bench_stringsearch(void)
{
    int i, j, found = 0;
    int tlen = (int)(sizeof(search_text) - 1);

    BENCH_START("stringsearch");
    for (i = 0; i < SS_ITERATIONS; i++) {
        for (j = 0; j < (int)NUM_PATTERNS; j++) {
            int plen = 0;
            while (patterns[j][plen]) plen++;
            if (boyer_moore(search_text, tlen, patterns[j], plen) >= 0)
                found++;
        }
    }
    BENCH_END("stringsearch");
    xprintf("  [stringsearch] found=%d/%d\r\n", found, SS_ITERATIONS * NUM_PATTERNS);
}
