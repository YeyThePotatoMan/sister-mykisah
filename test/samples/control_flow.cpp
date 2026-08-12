#include <cstdio>

int abs_val(int x) {
    if (x < 0)
        x = -x;
    return x;
}

int max3(int a, int b, int c) {
    int m = a;
    if (b > m)
        m = b;
    if (c > m)
        m = c;
    return m;
}

int sum_to(int n) {
    int s = 0;
    int i = 0;
    while (i < n) {
        s = s + i;
        i = i + 1;
    }
    return s;
}

int fact(int n) {
    int r = 1;
    for (int i = 2; i <= n; i = i + 1) {
        r = r * i;
    }
    return r;
}

void countdown(int n) {
    do {
        n = n - 1;
    } while (n > 0);
}
