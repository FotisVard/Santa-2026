/* Forward search for one missing number.

   Python calls elf_plan_forward. This file returns a recipe: each new value,
   the operation, and the two numbers it came from. It does not assign registers.

   Speed comes from allocation, not from a different search. The first call
   reserves the tables. Later calls clear only the slots they wrote and reuse
   the same memory. std::unordered_map is not used: every insert there asks
   the heap for a separate node.
*/

#include <algorithm>
#include <cstdint>
#include <vector>

#if defined(_MSC_VER)
#include <intrin.h>
#endif

namespace {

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

std::size_t mix_hash(std::uint64_t x) {
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return static_cast<std::size_t>(x);
}

/* Open-addressed set of positive integers. 0 means an empty slot, which is safe
   because every contest number is at least 1. clear() rewrites only the slots
   this search filled, so the block stays allocated for the next target.
*/
struct IntSet {
    std::vector<std::int64_t> keys;
    std::vector<int> touched;
    std::size_t mask = 0;

    void reserve_slots(std::size_t count) {
        std::size_t need = 16;
        std::size_t goal = count < 8 ? 16 : count * 2;
        while (need < goal) {
            need <<= 1;
        }
        if (keys.size() >= need) {
            return;
        }
        keys.assign(need, 0);
        touched.clear();
        mask = need - 1;
    }

    void clear() {
        for (int index : touched) {
            keys[static_cast<std::size_t>(index)] = 0;
        }
        touched.clear();
    }

    bool contains(std::int64_t key) const {
        if (keys.empty() || key == 0) {
            return false;
        }
        std::size_t slot = mix_hash(static_cast<std::uint64_t>(key)) & mask;
        for (;;) {
            std::int64_t found = keys[slot];
            if (found == 0) {
                return false;
            }
            if (found == key) {
                return true;
            }
            slot = (slot + 1) & mask;
        }
    }

    /* True when the key was not already present. */
    bool insert(std::int64_t key) {
        if (key == 0) {
            return false;
        }
        if (keys.empty() || touched.size() * 2 >= keys.size()) {
            grow(keys.empty() ? 16 : keys.size() * 2);
        }
        std::size_t slot = mix_hash(static_cast<std::uint64_t>(key)) & mask;
        for (;;) {
            std::int64_t found = keys[slot];
            if (found == key) {
                return false;
            }
            if (found == 0) {
                keys[slot] = key;
                touched.push_back(static_cast<int>(slot));
                return true;
            }
            slot = (slot + 1) & mask;
        }
    }

    void grow(std::size_t need) {
        std::vector<std::int64_t> old = std::move(keys);
        keys.assign(need, 0);
        mask = need - 1;
        touched.clear();
        for (std::int64_t key : old) {
            if (key != 0) {
                insert(key);
            }
        }
    }
};

struct Recipe {
    char op;
    std::int64_t left;
    std::int64_t right;
};

/* came-from table. Same reuse rule as IntSet: one block, cleared by the slots we wrote. */
struct RecipeMap {
    struct Slot {
        std::int64_t key;
        Recipe recipe;
    };
    std::vector<Slot> slots;
    std::vector<int> touched;
    std::size_t mask = 0;

    void reserve_slots(std::size_t count) {
        std::size_t need = 16;
        std::size_t goal = count < 8 ? 16 : count * 2;
        while (need < goal) {
            need <<= 1;
        }
        if (slots.size() >= need) {
            return;
        }
        slots.assign(need, Slot{0, Recipe{'+', 0, 0}});
        touched.clear();
        mask = need - 1;
    }

    void clear() {
        for (int index : touched) {
            slots[static_cast<std::size_t>(index)].key = 0;
        }
        touched.clear();
    }

    Recipe* find(std::int64_t key) {
        if (slots.empty() || key == 0) {
            return nullptr;
        }
        std::size_t slot = mix_hash(static_cast<std::uint64_t>(key)) & mask;
        for (;;) {
            if (slots[slot].key == 0) {
                return nullptr;
            }
            if (slots[slot].key == key) {
                return &slots[slot].recipe;
            }
            slot = (slot + 1) & mask;
        }
    }

    void put(std::int64_t key, Recipe recipe) {
        if (slots.empty() || touched.size() * 2 >= slots.size()) {
            grow(slots.empty() ? 16 : slots.size() * 2);
        }
        std::size_t slot = mix_hash(static_cast<std::uint64_t>(key)) & mask;
        for (;;) {
            if (slots[slot].key == key || slots[slot].key == 0) {
                if (slots[slot].key == 0) {
                    touched.push_back(static_cast<int>(slot));
                }
                slots[slot].key = key;
                slots[slot].recipe = recipe;
                return;
            }
            slot = (slot + 1) & mask;
        }
    }

    void grow(std::size_t need) {
        std::vector<Slot> old = std::move(slots);
        slots.assign(need, Slot{0, Recipe{'+', 0, 0}});
        mask = need - 1;
        touched.clear();
        for (const Slot& slot : old) {
            if (slot.key != 0) {
                put(slot.key, slot.recipe);
            }
        }
    }
};

struct Pair {
    char op;
    std::int64_t a;
    std::int64_t b;
};

/* Remembers (operation, left, right) so the same step is not tried twice in one layer. */
struct PairSet {
    struct Slot {
        Pair pair;
        std::uint8_t used;
    };
    std::vector<Slot> slots;
    std::vector<int> touched;
    std::size_t mask = 0;

    static std::size_t hash_pair(const Pair& pair) {
        std::uint64_t mixed = static_cast<std::uint64_t>(pair.a);
        mixed ^= static_cast<std::uint64_t>(pair.b) + 0x9e3779b97f4a7c15ULL + (mixed << 6) + (mixed >> 2);
        mixed ^= static_cast<unsigned char>(pair.op) + 0x9e3779b97f4a7c15ULL + (mixed << 6) + (mixed >> 2);
        return mix_hash(mixed);
    }

    void reserve_slots(std::size_t count) {
        std::size_t need = 16;
        std::size_t goal = count < 8 ? 16 : count * 2;
        while (need < goal) {
            need <<= 1;
        }
        if (slots.size() >= need) {
            return;
        }
        slots.assign(need, Slot{Pair{'+', 0, 0}, 0});
        touched.clear();
        mask = need - 1;
    }

    void clear() {
        for (int index : touched) {
            slots[static_cast<std::size_t>(index)].used = 0;
        }
        touched.clear();
    }

    /* True when this pair was not already stored. */
    bool insert(Pair pair) {
        if (slots.empty() || touched.size() * 2 >= slots.size()) {
            grow(slots.empty() ? 16 : slots.size() * 2);
        }
        std::size_t slot = hash_pair(pair) & mask;
        for (;;) {
            if (slots[slot].used == 0) {
                slots[slot].pair = pair;
                slots[slot].used = 1;
                touched.push_back(static_cast<int>(slot));
                return true;
            }
            const Pair& found = slots[slot].pair;
            if (found.op == pair.op && found.a == pair.a && found.b == pair.b) {
                return false;
            }
            slot = (slot + 1) & mask;
        }
    }

    void grow(std::size_t need) {
        std::vector<Slot> old = std::move(slots);
        slots.assign(need, Slot{Pair{'+', 0, 0}, 0});
        mask = need - 1;
        touched.clear();
        for (const Slot& slot : old) {
            if (slot.used != 0) {
                insert(slot.pair);
            }
        }
    }
};

struct Scored {
    std::int64_t value;
    double score;
    int seen_at;
};

struct Step {
    std::int64_t value;
    char op;
    std::int64_t left;
    std::int64_t right;
};

/* All working memory for every search on this thread. It grows to the largest
   puzzle seen and is then reused. Python does not allocate any of it.
*/
struct Scratch {
    IntSet seeds;
    IntSet known;
    IntSet uniq;
    IntSet emitted;
    RecipeMap came;
    PairSet seen_pairs;
    std::vector<std::int64_t> seed_list;
    std::vector<std::int64_t> frontier;
    std::vector<std::int64_t> pool;
    std::vector<std::int64_t> discovered;
    std::vector<std::int64_t> partners;
    std::vector<std::int64_t> walk;
    std::vector<Scored> ranked;
    std::vector<Step> plan;
    IntSet owned;

    void release_entries() {
        seeds.clear();
        known.clear();
        uniq.clear();
        emitted.clear();
        came.clear();
        seen_pairs.clear();
        seed_list.clear();
        frontier.clear();
        pool.clear();
        discovered.clear();
        partners.clear();
        walk.clear();
        ranked.clear();
        plan.clear();
        owned.clear();
    }
};

Scratch& scratch_for_this_thread() {
    thread_local Scratch scratch;
    return scratch;
}

/* Drop duplicates, score each value once, and keep the cap values closest to the target. */
void keep_best(std::vector<std::int64_t>* values, std::int64_t target, int cap, Scratch* scratch) {
    scratch->uniq.clear();
    scratch->ranked.clear();
    scratch->ranked.reserve(values->size());
    int order = 0;
    for (std::int64_t value : *values) {
        if (!scratch->uniq.insert(value)) {
            continue;
        }
        scratch->ranked.push_back(Scored{value, score_value(value, target), order});
        ++order;
    }
    auto closer = [](const Scored& left, const Scored& right) {
        if (left.score != right.score) {
            return left.score < right.score;
        }
        return left.seen_at < right.seen_at;
    };
    if (cap >= 0 && static_cast<int>(scratch->ranked.size()) > cap) {
        std::partial_sort(
            scratch->ranked.begin(),
            scratch->ranked.begin() + cap,
            scratch->ranked.end(),
            closer
        );
        scratch->ranked.resize(static_cast<std::size_t>(cap));
    } else {
        std::sort(scratch->ranked.begin(), scratch->ranked.end(), closer);
    }
    values->clear();
    for (const Scored& item : scratch->ranked) {
        values->push_back(item.value);
    }
}

/* Children before the number they build. A cycle makes the plan illegal. */
bool reconstruct(std::int64_t target, Scratch* scratch) {
    scratch->plan.clear();
    scratch->emitted.clear();
    scratch->walk.clear();
    for (std::int64_t seed : scratch->seed_list) {
        scratch->emitted.insert(seed);
    }
    std::vector<std::int64_t> stack_values;
    std::vector<int> stack_phase;
    stack_values.push_back(target);
    stack_phase.push_back(0);
    while (!stack_values.empty()) {
        std::int64_t value = stack_values.back();
        int phase = stack_phase.back();
        if (scratch->emitted.contains(value)) {
            stack_values.pop_back();
            stack_phase.pop_back();
            continue;
        }
        Recipe* recipe = scratch->came.find(value);
        if (recipe == nullptr) {
            return false;
        }
        if (phase == 0) {
            if (std::find(scratch->walk.begin(), scratch->walk.end(), value) != scratch->walk.end()) {
                return false;
            }
            scratch->walk.push_back(value);
            stack_phase.back() = 1;
            stack_values.push_back(recipe->left);
            stack_phase.push_back(0);
            continue;
        }
        if (phase == 1) {
            stack_phase.back() = 2;
            stack_values.push_back(recipe->right);
            stack_phase.push_back(0);
            continue;
        }
        scratch->plan.push_back(Step{value, recipe->op, recipe->left, recipe->right});
        scratch->emitted.insert(value);
        scratch->walk.pop_back();
        stack_values.pop_back();
        stack_phase.pop_back();
    }
    return true;
}

/* Try one ordered operation. Records a new value. Returns true when that value is the target. */
bool consider(Scratch* scratch, char op, std::int64_t a, std::int64_t b, std::int64_t target, std::int64_t limit) {
    if (a <= 0 || b <= 0) {
        return false;
    }
    if (!scratch->seen_pairs.insert(Pair{op, a, b})) {
        return false;
    }
    std::int64_t result = 0;
    if (!compute(op, a, b, limit, &result) || scratch->known.contains(result)) {
        return false;
    }
    scratch->known.insert(result);
    scratch->came.put(result, Recipe{op, a, b});
    scratch->discovered.push_back(result);
    return result == target;
}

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

    Scratch& scratch = scratch_for_this_thread();
    scratch.release_entries();

    std::size_t expected = static_cast<std::size_t>(have_count) + static_cast<std::size_t>(depth) * static_cast<std::size_t>(keep) + 8;
    std::size_t pair_slots = static_cast<std::size_t>(keep) * static_cast<std::size_t>(partner_cap) * 8 + 32;
    scratch.seeds.reserve_slots(static_cast<std::size_t>(have_count) + 4);
    scratch.known.reserve_slots(expected);
    scratch.uniq.reserve_slots(expected);
    scratch.emitted.reserve_slots(expected);
    scratch.came.reserve_slots(expected);
    scratch.seen_pairs.reserve_slots(pair_slots);
    scratch.seed_list.reserve(static_cast<std::size_t>(have_count));
    scratch.discovered.reserve(static_cast<std::size_t>(keep) * 8);

    for (int index = 0; index < have_count; ++index) {
        if (scratch.seeds.insert(have[index])) {
            scratch.seed_list.push_back(have[index]);
            scratch.known.insert(have[index]);
        }
    }
    if (scratch.known.contains(target)) {
        return 0;
    }
    if (target <= 0 || target > limit) {
        return -1;
    }

    scratch.frontier = scratch.seed_list;
    const char op_order[] = {'+', '-', '*', '/'};
    bool found = false;

    for (int layer = 0; layer < depth && !found; ++layer) {
        keep_best(&scratch.pool, target, partner_cap, &scratch);
        scratch.partners = scratch.seed_list;
        scratch.uniq.clear();
        for (std::int64_t seed : scratch.seed_list) {
            scratch.uniq.insert(seed);
        }
        for (std::int64_t value : scratch.pool) {
            if (scratch.uniq.insert(value)) {
                scratch.partners.push_back(value);
            }
        }

        scratch.discovered.clear();
        scratch.seen_pairs.clear();

        for (std::int64_t left : scratch.frontier) {
            if (consider(&scratch, '+', left, left, target, limit) || consider(&scratch, '*', left, left, target, limit)) {
                found = true;
                break;
            }
            for (std::int64_t right : scratch.partners) {
                for (char op : op_order) {
                    if (consider(&scratch, op, left, right, target, limit)) {
                        found = true;
                        break;
                    }
                    if (left != right && consider(&scratch, op, right, left, target, limit)) {
                        found = true;
                        break;
                    }
                }
                if (found) {
                    break;
                }
            }
            if (found) {
                break;
            }
        }
        if (found || scratch.discovered.empty()) {
            break;
        }
        keep_best(&scratch.discovered, target, keep, &scratch);
        scratch.frontier.swap(scratch.discovered);
        scratch.pool.insert(scratch.pool.end(), scratch.frontier.begin(), scratch.frontier.end());
    }

    if (!found) {
        return -1;
    }
    if (!reconstruct(target, &scratch)) {
        return -1;
    }
    if (static_cast<int>(scratch.plan.size()) > max_steps) {
        return -2;
    }
    for (int index = 0; index < static_cast<int>(scratch.plan.size()); ++index) {
        const Step& step = scratch.plan[static_cast<std::size_t>(index)];
        values[index] = step.value;
        ops[index] = step.op;
        lefts[index] = step.left;
        rights[index] = step.right;
    }
    return static_cast<int>(scratch.plan.size());
}

/* Double-and-add plan. 0 means the target is already known. -1 means it cannot be built. */
int elf_plan_binary(
    const std::int64_t* have,
    int have_count,
    std::int64_t target,
    std::int64_t limit,
    std::int64_t* values,
    char* ops,
    std::int64_t* lefts,
    std::int64_t* rights,
    int max_steps
) {
    if ((have == nullptr && have_count > 0) || values == nullptr || ops == nullptr || lefts == nullptr || rights == nullptr) {
        return -1;
    }
    if (have_count < 0 || max_steps < 1) {
        return -1;
    }
    int count = fill_binary(have, have_count, target, limit);
    if (count <= 0) {
        return count;
    }
    return write_plan(values, ops, lefts, rights, max_steps);
}

/* Factor plan, including the plain double-and-add plan when that is shorter. */
int elf_plan_factor(
    const std::int64_t* have,
    int have_count,
    std::int64_t target,
    std::int64_t limit,
    int depth,
    std::int64_t* values,
    char* ops,
    std::int64_t* lefts,
    std::int64_t* rights,
    int max_steps
) {
    if ((have == nullptr && have_count > 0) || values == nullptr || ops == nullptr || lefts == nullptr || rights == nullptr) {
        return -1;
    }
    if (have_count < 0 || max_steps < 1) {
        return -1;
    }
    if (depth < 0) {
        depth = 0;
    }
    int count = fill_factor(have, have_count, target, limit, depth);
    if (count <= 0) {
        return count;
    }
    return write_plan(values, ops, lefts, rights, max_steps);
}


}  // extern "C"