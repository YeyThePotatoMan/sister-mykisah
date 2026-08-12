#include <cstdio>

int dot(const int *a, const int *b, int n) {
    int s = 0;
    for (int i = 0; i < n; i = i + 1) {
        s = s + a[i] * b[i];
    }
    return s;
}

void greet(const char *name) {
    printf("hello %s\n", name);
}
