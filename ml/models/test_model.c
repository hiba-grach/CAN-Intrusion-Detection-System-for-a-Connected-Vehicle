#include <stdio.h>
#include <stdlib.h>
#include "ids_tree.h"
int main(void) {
    char line[1024]; float f[IDS_NUM_FEATURES]; int n = 0, bad = 0;
    fgets(line, sizeof line, stdin);                       /* header */
    while (fgets(line, sizeof line, stdin)) {
        char *p = line;
        for (int i = 0; i < IDS_NUM_FEATURES; i++) { f[i] = strtof(p, &p); if (*p == ',') p++; }
        int expected = atoi(p);
        if (ids_tree_predict(f) != expected) bad++;
        n++;
    }
    printf("%d vectors, %d mismatches\n", n, bad);
    return bad != 0;
}