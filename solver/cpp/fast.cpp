/* Forward search for one missing number.

   Python calls elf_plan_forward. This file returns a recipe: each new value,
   the operation, and the two numbers it came from. It does not assign registers.
   Python still checks the finished program.

   A layer takes the numbers found so far, combines each of them with a small
   set of partners, and keeps only the results closest to the target.
*/

#include <algorithm>
#include <cstdint>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#if defined(_MSC_VER)
#include <intrin.h>
#endif

namespace {

/* Bits in a positive integer. Used only as a small tie-break in the score. */
int bit_length(std::int64_t value) {
    if (value <= 0) {
        return 0;
    }
    auto bits = static_cast<std::uint64_t>(value);
#if defined(_MSC_VER)
    unsigned long index = 0;
    _BitScanReverse64(&index, bits);
    return static_cast<int>(index) + 1;
#else
    return 64 - __builtin_clzll(bits);
#endif
}

/* One contest step. Writes the result and returns false when the step is illegal. */
bool compute(char op, std::int64_t a, std::int64_t b, std::int64_t limit, std::int64_t* out) {
    if (a <= 0 || b <= 0) {
        return false;
    }
    std::int64_t result = 0;
    if (op == '+') {
        if (a > limit - b) {
            return false;
        }
        result = a + b;
    } else if (op == '-') {
        if (a <= b) {
            return false;
        }
        result = a - b;
    } else if (op == '*') {
        if (b > limit || a > limit / b) {
            return false;
        }
        result = a * b;
    } else if (op == '/') {
        if (a < b || a % b != 0) {
            return false;
        }
        result = a / b;
    } else {
        return false;
    }
    if (result <= 0 || result > limit) {
        return false;
    }
    *out = result;
    return true;
}

/* Lower means closer to the target. A divisor of the target ranks ahead of a random number. */
double score_value(std::int64_t value, std::int64_t target) {
    if (value == target) {
        return -1e18;
    }
    double score = 0.0;
    if (value > target) {
        if (target != 0 && value % target == 0) {
            score -= 200.0;
        }
        score += 50.0 + static_cast<double>(value) / static_cast<double>(target);
    } else if (value > 0 && target % value == 0) {
        score -= 100.0;
        score += static_cast<double>(target - value) / static_cast<double>(target);
    } else {
        score += static_cast<double>(target - value) / static_cast<double>(target);
    }
    score += bit_length(value) * 0.01;
    return score;
}

struct Scored {
    std::int64_t value;
    double score;
    int seen_at;
};

/* Drop duplicates, score each value once, and keep the cap values closest to the target. */
void keep_best(std::vector<std::int64_t>* values, std::int64_t target, int cap) {
    std::unordered_set<std::int64_t> seen;
    std::vector<Scored> ranked;
    ranked.reserve(values->size());
    seen.reserve(values->size());
    int order = 0;
    for (std::int64_t value : *values) {
        if (!seen.insert(value).second) {
            continue;
        }
        ranked.push_back(Scored{value, score_value(value, target), order});
        ++order;
    }
    auto closer = [](const Scored& left, const Scored& right) {
        if (left.score != right.score) {
            return left.score < right.score;
        }
        return left.seen_at < right.seen_at;
    };
    if (cap >= 0 && static_cast<int>(ranked.size()) > cap) {
        std::partial_sort(ranked.begin(), ranked.begin() + cap, ranked.end(), closer);
        ranked.resize(static_cast<std::size_t>(cap));
    } else {
        std::sort(ranked.begin(), ranked.end(), closer);
    }
    values->clear();
    values->reserve(ranked.size());
    for (const Scored& item : ranked) {
        values->push_back(item.value);
    }
}

struct Recipe {
    char op;
    std::int64_t left;
    std::int64_t right;
};

struct Step {
    std::int64_t value;
    char op;
    std::int64_t left;
    std::int64_t right;
};

struct Pair {
    char op;
    std::int64_t a;
    std::int64_t b;
    bool operator==(const Pair& other) const {
        return op == other.op && a == other.a && b == other.b;
    }
};

struct PairHash {
    std::size_t operator()(const Pair& pair) const {
        std::size_t mixed = std::hash<std::int64_t>{}(pair.a);
        mixed ^= std::hash<std::int64_t>{}(pair.b) + 0x9e3779b97f4a7c15ULL + (mixed << 6) + (mixed >> 2);
        mixed ^= static_cast<unsigned char>(pair.op) + 0x9e3779b97f4a7c15ULL + (mixed << 6) + (mixed >> 2);
        return mixed;
    }
};

/* Walk the came-from map back to a starting value. Rejects a cycle. */
bool reconstruct(
    std::int64_t target,
    const std::unordered_map<std::int64_t, Recipe>& came,
    const std::unordered_set<std::int64_t>& seeds,
    std::vector<Step>* plan
) {
    plan->clear();
    std::unordered_set<std::int64_t> emitted = seeds;
    std::unordered_set<std::int64_t> on_stack;

    auto walk = [&](auto&& self, std::int64_t value) -> bool {
        if (emitted.count(value) != 0) {
            return true;
        }
        auto found = came.find(value);
        if (found == came.end()) {
            return false;
        }
        if (!on_stack.insert(value).second) {
            return false;
        }
        const Recipe& recipe = found->second;
        if (!self(self, recipe.left) || !self(self, recipe.right)) {
            return false;
        }
        plan->push_back(Step{value, recipe.op, recipe.left, recipe.right});
        emitted.insert(value);
        on_stack.erase(value);
        return true;
    };
    return walk(walk, target);
}

struct Search {
    std::int64_t target;
    std::int64_t limit;
    std::unordered_set<std::int64_t> seeds;
    std::unordered_set<std::int64_t> known;
    std::unordered_map<std::int64_t, Recipe> came;
    std::unordered_set<Pair, PairHash> seen_pairs;
    std::vector<std::int64_t> discovered;
    bool found = false;

    /* Try one ordered operation. Records a new value. Returns true when that value is the target. */
    bool consider(char op, std::int64_t a, std::int64_t b) {
        if (found || a <= 0 || b <= 0) {
            return found;
        }
        if (!seen_pairs.insert(Pair{op, a, b}).second) {
            return false;
        }
        std::int64_t result = 0;
        if (!compute(op, a, b, limit, &result) || known.count(result) != 0) {
            return false;
        }
        known.insert(result);
        came.emplace(result, Recipe{op, a, b});
        discovered.push_back(result);
        found = result == target;
        return found;
    }
};

}  // namespace

extern "C" {

/* Same arithmetic as elf.model.compute. Returns 1 and writes *out, or 0. */
int elf_compute(char op, std::int64_t a, std::int64_t b, std::int64_t limit, std::int64_t* out) {
    return compute(op, a, b, limit, out) ? 1 : 0;
}

/* Steps written into the four buffers.
   0 means the target was already known.
   -1 means no plan. -2 means the plan does not fit in max_steps.
*/
int elf_plan_forward(
    const std::int64_t* have,
    int have_count,
    std::int64_t target,
    std::int64_t limit,
    int depth,
    int keep,
    int partner_cap,
    std::int64_t* values,
    char* ops,
    std::int64_t* lefts,
    std::int64_t* rights,
    int max_steps
) {
    if (have == nullptr || values == nullptr || ops == nullptr || lefts == nullptr || rights == nullptr) {
        return -1;
    }
    if (have_count < 0 || depth < 0 || keep < 1 || partner_cap < 1 || max_steps < 1) {
        return -1;
    }

    Search search;
    search.target = target;
    search.limit = limit;
    std::vector<std::int64_t> seeds;
    seeds.reserve(static_cast<std::size_t>(have_count));
    search.known.reserve(static_cast<std::size_t>(have_count) * 8);
    for (int index = 0; index < have_count; ++index) {
        if (search.seeds.insert(have[index]).second) {
            seeds.push_back(have[index]);
            search.known.insert(have[index]);
        }
    }
    if (search.known.count(target) != 0) {
        return 0;
    }
    if (target <= 0 || target > limit) {
        return -1;
    }

    std::vector<std::int64_t> frontier = seeds;
    std::vector<std::int64_t> pool;
    const char op_order[] = {'+', '-', '*', '/'};

    for (int layer = 0; layer < depth && !search.found; ++layer) {
        keep_best(&pool, target, partner_cap);
        std::vector<std::int64_t> partners = seeds;
        std::unordered_set<std::int64_t> seen_partner(seeds.begin(), seeds.end());
        partners.reserve(seeds.size() + pool.size());
        for (std::int64_t value : pool) {
            if (seen_partner.insert(value).second) {
                partners.push_back(value);
            }
        }

        search.discovered.clear();
        search.seen_pairs.clear();
        search.seen_pairs.reserve(static_cast<std::size_t>(frontier.size()) * partners.size());

        for (std::int64_t left : frontier) {
            search.consider('+', left, left);
            if (search.found) {
                break;
            }
            search.consider('*', left, left);
            if (search.found) {
                break;
            }
            for (std::int64_t right : partners) {
                for (char op : op_order) {
                    search.consider(op, left, right);
                    if (search.found) {
                        break;
                    }
                    if (left != right) {
                        search.consider(op, right, left);
                    }
                    if (search.found) {
                        break;
                    }
                }
                if (search.found) {
                    break;
                }
            }
            if (search.found) {
                break;
            }
        }
        if (search.found || search.discovered.empty()) {
            break;
        }
        keep_best(&search.discovered, target, keep);
        frontier.swap(search.discovered);
        pool.insert(pool.end(), frontier.begin(), frontier.end());
    }

    if (!search.found) {
        return -1;
    }
    std::vector<Step> plan;
    if (!reconstruct(target, search.came, search.seeds, &plan)) {
        return -1;
    }
    if (static_cast<int>(plan.size()) > max_steps) {
        return -2;
    }
    for (int index = 0; index < static_cast<int>(plan.size()); ++index) {
        values[index] = plan[static_cast<std::size_t>(index)].value;
        ops[index] = plan[static_cast<std::size_t>(index)].op;
        lefts[index] = plan[static_cast<std::size_t>(index)].left;
        rights[index] = plan[static_cast<std::size_t>(index)].right;
    }
    return static_cast<int>(plan.size());
}

}  // extern "C"