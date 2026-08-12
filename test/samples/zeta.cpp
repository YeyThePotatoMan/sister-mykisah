#include <cstdio>

int fib(int n) {
    if (n < 2)
        return n;
    int a = 0;
    int b = 1;
    for (int i = 2; i <= n; i = i + 1) {
        int t = a + b;
        a = b;
        b = t;
    }
    return b;
}

int is_prime(int n) {
    if (n < 2)
        return 0;
    int i = 2;
    while (i * i <= n) {
        if (n % i == 0)
            return 0;
        i = i + 1;
    }
    return 1;
}

void banner(const char *s) {
    printf("=== %s ===\n", s);
}

int main() {
    banner("zeta demo");
    int vals[5] = {2, 3, 5, 7, 11};
    int total = 0;
    for (int i = 0; i < 5; i = i + 1) {
        total = total + vals[i];
        if (is_prime(vals[i]))
            printf("%d is prime\n", vals[i]);
    }
    printf("fib(10)=%d total=%d\n", fib(10), total);
    return 0;
}
