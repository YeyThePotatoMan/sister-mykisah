#include <cstdio>

struct Point {
    int x;
    int y;
};

int manhattan(const Point *p) {
    return p->x + p->y;
}

void scale(Point *p, int k) {
    p->x = p->x * k;
    p->y = p->y * k;
}
