#include <cstdio>

int add(int a, int b) {
    return a + b;
}

int mul(int a, int b) {
    int r = a * b;
    r = r + 1;
    return r;
}

long shift(long a, int b) {
    return (a << b) & 0xff;
}
