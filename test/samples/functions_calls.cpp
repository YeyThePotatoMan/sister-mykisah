#include <cstdio>

int square(int x) {
    return x * x;
}

int cube(int x) {
    return x * square(x);
}

int poly(int x) {
    return square(x) + cube(x) + 1;
}
