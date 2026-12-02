// plan.cpp version 3
//
// elf_plan(held values, target, limit) -> list of steps that create the target.
//
// Order:
//   1. one_step     target is one + - * / of two values we already hold
//   2. forward      same test, but only against the first 40 held values
//   3. plan_rec     use a held m as a base: t = q*m + r
//   4. append_naf   chain from 1, digits -1, 0, +1. Shorter than binary on numbers like 31.
//   5. append_binary chain from 1 by doubling. Always stays <= target, so it is always legal.
//
// g++ -O3 -std=c++17 -shared -static -o cpp/plan.dll cpp/plan.cpp

#include <cstdint>
#include <cstring>
#include <vector>

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

extern "C" {

struct PlanStep {
    int64_t value;   // the number this step creates
    char op;         // '+', '-', '*', '/'
    int64_t left;    // first input, must already exist
    int64_t right;   // second input, must already exist
};

// Flat hash set of the numbers that already exist before this call.
struct Held {
    int64_t* keys;
    int cap;
};

static bool has(const Held& h, int64_t v) {
    if (v <= 0) return false;
    uint64_t idx = (uint64_t)v % (uint64_t)h.cap;
    for (int i = 0; i < h.cap; ++i) {
        int64_t k = h.keys[(idx + i) % h.cap];
        if (k == 0) return false;
        if (k == v) return true;
    }
    return false;
}

static void insert(Held& h, int64_t v) {
    if (v <= 0 || has(h, v)) return;
    uint64_t idx = (uint64_t)v % (uint64_t)h.cap;
    for (int i = 0; i < h.cap; ++i) {
        int slot = (idx + i) % h.cap;
        if (h.keys[slot] == 0) { h.keys[slot] = v; return; }
    }
}

// a * b without signed overflow, and only if the product is inside the limit.
static bool mul_ok(int64_t a, int64_t b, int64_t limit, int64_t* out) {
    if (a <= 0 || b <= 0 || a > limit / b) return false;
    *out = a * b;
    return true;
}

// True if v was held at the start, or an earlier step of THIS plan already made it.
static bool known(const Held& base, const PlanStep* steps, int n, int64_t v) {
    if (has(base, v)) return true;
    for (int i = 0; i < n; ++i) if (steps[i].value == v) return true;
    return false;
}

// Any positive number we can divide by itself to obtain 1.
static int64_t any_seed(const Held& base, const PlanStep* steps, int n) {
    int64_t seed = 0;
    for (int i = 0; i < base.cap; ++i) {
        int64_t v = base.keys[i];
        if (v > 0 && (seed == 0 || v < seed)) seed = v;
    }
    for (int i = 0; i < n; ++i) {
        int64_t v = steps[i].value;
        if (v > 0 && (seed == 0 || v < seed)) seed = v;
    }
    return seed;
}

// Append one step, unless that value already exists. Returns false if it would be illegal.
static bool emit(const Held& base, PlanStep* out, int* n, int cap, int64_t limit,
                 int64_t v, char op, int64_t a, int64_t b) {
    if (v <= 0 || v > limit || *n >= cap) return false;
    if (known(base, out, *n, v)) return true;
    out[(*n)++] = {v, op, a, b};
    return true;
}

// Fallback. Read the bits of the target from the top.
// 13 = 1101b becomes double, add 1, double, double, add 1.
// Every intermediate is <= target, so this never breaks the limit.
static int append_binary(const Held& base, PlanStep* out, int n, int cap,
                         int64_t target, int64_t limit) {
    if (known(base, out, n, target)) return n;
    if (!known(base, out, n, 1)) {
        int64_t seed = any_seed(base, out, n);
        if (seed == 0) return -1;
        if (!emit(base, out, &n, cap, limit, 1, '/', seed, seed)) return -1;
    }
    if (target == 1) return n;
    int msb = 63 - __builtin_clzll((uint64_t)target);
    int64_t acc = 1;
    for (int bit = msb - 1; bit >= 0; --bit) {
        int64_t doubled = acc * 2;
        if (doubled <= 0 || doubled > limit) return -1;
        if (!emit(base, out, &n, cap, limit, doubled, '+', acc, acc)) return -1;
        acc = doubled;
        if ((target >> bit) & 1) {
            int64_t added = acc + 1;
            if (added <= 0 || added > limit) return -1;
            if (!emit(base, out, &n, cap, limit, added, '+', acc, 1)) return -1;
            acc = added;
        }
    }
    return acc == target ? n : -1;
}

// Same idea as binary, but a run of 1-bits can become "the next power of two, then subtract 1".
// 31 = 11111b is five doubles and a subtract, instead of a double-and-add on every bit.
// This sometimes steps to target+1, which is illegal when that is above the limit.
// Caller then uses append_binary.
static int append_naf(const Held& base, PlanStep* out, int n, int cap,
                      int64_t target, int64_t limit) {
    if (known(base, out, n, target)) return n;
    int digits[80];
    int len = 0;
    uint64_t x = (uint64_t)target;
    while (x) {
        if (x & 1ULL) {
            int z = ((x & 3ULL) == 3ULL) ? -1 : 1;
            digits[len++] = z;
            if (z < 0) x += 1; else x -= 1;
        } else {
            digits[len++] = 0;
        }
        x >>= 1;
    }
    if (len == 0) return -1;
    if (!known(base, out, n, 1)) {
        int64_t seed = any_seed(base, out, n);
        if (seed == 0) return -1;
        if (!emit(base, out, &n, cap, limit, 1, '/', seed, seed)) return -1;
    }
    int64_t acc = 1;  // the leading digit is always +1
    for (int i = len - 2; i >= 0; --i) {
        if (acc > limit / 2) return -1;
        int64_t doubled = acc * 2;
        if (!emit(base, out, &n, cap, limit, doubled, '+', acc, acc)) return -1;
        acc = doubled;
        if (digits[i] == 1) {
            int64_t added = acc + 1;
            if (added > limit) return -1;
            if (!emit(base, out, &n, cap, limit, added, '+', acc, 1)) return -1;
            acc = added;
        } else if (digits[i] == -1) {
            int64_t sub = acc - 1;
            if (sub <= 0 || sub > limit) return -1;
            if (!emit(base, out, &n, cap, limit, sub, '-', acc, 1)) return -1;
            acc = sub;
        }
    }
    return acc == target ? n : -1;
}

static int append_small(const Held& base, PlanStep* out, int n, int cap,
                        int64_t target, int64_t limit) {
    int n1 = append_naf(base, out, n, cap, target, limit);
    if (n1 >= 0) return n1;
    return append_binary(base, out, n, cap, target, limit);
}

// Recursive planner.
// depth 12 is the original target. Deeper calls are the smaller pieces q and r.
// Returns the new length of `out`, or -1.
static int plan_rec(const Held& base, PlanStep* out, int n, int cap,
                    int64_t target, int64_t limit, int depth) {
    if (target <= 0 || target > limit) return -1;
    if (known(base, out, n, target)) return n;
    if (n >= cap) return -1;
    // A tiny target is cheaper to build from 1 than to keep splitting.
    if (depth <= 0 || target < 64) return append_small(base, out, n, cap, target, limit);

    // div  = largest held number that divides the target exactly
    // top[] = the three largest held numbers below the target, used as bases
    int64_t div = 0;
    int64_t top[3] = {0, 0, 0};
    auto consider_base = [&](int64_t m) {
        if (m <= 1 || m >= target) return;
        if (target % m == 0 && m > div) div = m;
        for (int k = 0; k < 3; ++k) {
            if (m > top[k]) {
                for (int s = 2; s > k; --s) top[s] = top[s - 1];
                top[k] = m;
                break;
            }
        }
    };
    for (int i = 0; i < base.cap; ++i) consider_base(base.keys[i]);
    for (int i = 0; i < n; ++i) consider_base(out[i].value);

    int best = -1;
    PlanStep bestbuf[256];
    auto keep = [&](int n2) {
        if (n2 >= 0 && n2 <= cap && (best < 0 || n2 < best)) {
            best = n2;
            std::memcpy(bestbuf, out, (size_t)n2 * sizeof(PlanStep));
        }
    };

    // Exact split: target = q * div. Pay for q, then one multiply.
    if (div > 1) {
        int64_t q = target / div;
        int n1 = plan_rec(base, out, n, cap, q, limit, depth - 1);
        if (n1 >= 0 && n1 < cap && known(base, out, n1, q)) {
            int n2 = n1;
            if (emit(base, out, &n2, cap, limit, target, '*', q, div)) keep(n2);
        }
    }

    // Remainder split, and only at the root: t = q*m + r.
    // Skip it when both pieces are still huge. That case is no shorter than a chain from 1.
    int fan = (depth == 12) ? 3 : 1;
    for (int k = 0; k < fan; ++k) {
        int64_t m = top[k];
        if (m <= 1 || m >= target || target % m == 0) continue;
        int64_t q = target / m;
        int64_t r = target % m;
        if (q <= 0 || r <= 0) continue;
        bool easy = q <= 1000000 || r <= 1000000 || known(base, out, n, q) || known(base, out, n, r);
        if (!easy) continue;
        int n1 = plan_rec(base, out, n, cap, q, limit, depth - 1);
        if (n1 < 0) continue;
        int n2 = plan_rec(base, out, n1, cap, r, limit, depth - 1);
        if (n2 < 0 || n2 >= cap) continue;
        int64_t prod = 0;
        if (!mul_ok(q, m, limit, &prod)) continue;
        if (!emit(base, out, &n2, cap, limit, prod, '*', q, m)) continue;
        if (!emit(base, out, &n2, cap, limit, target, '+', prod, r)) continue;
        keep(n2);
    }

    keep(append_small(base, out, n, cap, target, limit));
    if (best < 0) return -1;
    std::memcpy(out, bestbuf, (size_t)best * sizeof(PlanStep));
    return best;
}

// One instruction using only numbers that were already held. No recursion.
static int one_step(const Held& h, int64_t target, int64_t limit, PlanStep* out) {
    for (int i = 0; i < h.cap; ++i) {
        int64_t a = h.keys[i];
        if (a <= 0) continue;
        if (a < target && target % a == 0) {
            int64_t b = target / a;
            int64_t prod = 0;
            if (has(h, b) && mul_ok(a, b, limit, &prod) && prod == target) {
                *out = {target, '*', a, b};
                return 1;
            }
        }
        if (a > target && a % target == 0) {
            int64_t b = a / target;
            if (b > 0 && has(h, b)) { *out = {target, '/', a, b}; return 1; }
        }
        int64_t other = target - a;
        if (other > 0 && has(h, other)) { *out = {target, '+', a, other}; return 1; }
        if (a > target && has(h, a - target)) { *out = {target, '-', a, a - target}; return 1; }
    }
    return 0;
}

// Same four operations, but we only look at 40 held values so the pair loop stays small.
static int forward(const Held& h, int64_t target, int64_t limit, PlanStep* out) {
    std::vector<int64_t> pool;
    for (int i = 0; i < h.cap; ++i) {
        int64_t v = h.keys[i];
        if (v > 0 && v <= limit) pool.push_back(v);
    }
    if (pool.size() > 40) pool.resize(40);
    for (size_t i = 0; i < pool.size(); ++i) {
        for (size_t j = 0; j < pool.size(); ++j) {
            int64_t a = pool[i], b = pool[j], prod = 0;
            if (a + b == target) { *out = {target, '+', a, b}; return 1; }
            if (a > b && a - b == target) { *out = {target, '-', a, b}; return 1; }
            if (b && a % b == 0 && a / b == target) { *out = {target, '/', a, b}; return 1; }
            if (mul_ok(a, b, limit, &prod) && prod == target) { *out = {target, '*', a, b}; return 1; }
        }
    }
    return 0;
}

// Python checks this. An old DLL does not have it, so the wrong file cannot run quietly.
EXPORT int elf_version(void) { return 3; }

// Entry point. have[] is every number already built. out_plan receives the new steps.
EXPORT int elf_plan(const int64_t* have, int have_count,
                    int64_t target, int64_t limit,
                    PlanStep* out_plan, int max_steps) {
    if (target <= 0 || target > limit || have_count <= 0 || max_steps <= 0) return 0;
    int cap = 1;
    int need = have_count + 300;
    while (cap < need * 2) cap <<= 1;
    std::vector<int64_t> keys(cap, 0);
    Held h{keys.data(), cap};
    for (int i = 0; i < have_count; ++i) insert(h, have[i]);
    if (has(h, target)) return 0;

    int room = max_steps < 256 ? max_steps : 256;
    PlanStep buf[256];
    int best_len = room + 1;
    PlanStep best[256];

    if (one_step(h, target, limit, buf)) {
        best[0] = buf[0];
        best_len = 1;
    }
    if (best_len > 2 && forward(h, target, limit, buf)) {
        best[0] = buf[0];
        best_len = 1;
    }
    if (best_len > 3) {
        int n = plan_rec(h, buf, 0, room, target, limit, 12);
        if (n > 0 && n < best_len) {
            for (int i = 0; i < n; ++i) best[i] = buf[i];
            best_len = n;
        }
    }
    if (best_len > room) return 0;
    for (int i = 0; i < best_len; ++i) out_plan[i] = best[i];
    return best_len;
}

}

