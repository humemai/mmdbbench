#include "bakeoff.h"

#include <assert.h>
#include <math.h>
#include <sqlite3.h>
#include <stdio.h>

static void check(bk_index *h, const float *query, const uint64_t *expected, const float *distances,
                  uint32_t count) {
    uint64_t ids[4];
    float scores[4];
    uint32_t n;
    assert(bk_search(h, query, 4, 1, ids, scores, &n) == BK_OK);
    assert(n == count);
    for (uint32_t i = 0; i < n; ++i) {
        assert(ids[i] == expected[i]);
        assert(fabsf(scores[i] - distances[i]) < 1e-6f);
    }
}

static void replay(int metric) {
    bk_index *h = NULL;
    assert(bk_open(2, metric, "{\"capacity_hint\":2}", 2, &h) == BK_OK);
    const float query[] = {3, 0};
    const float base[] = {1, 0, 3, 4};
    const uint64_t ids[] = {7, 42};
    const uint32_t tags[] = {1, 2};
    const int cosine = metric == BK_METRIC_COSINE;
    check(h, query, NULL, NULL, 0);

    // Reject the whole batch when the second row repeats the first id.
    const uint64_t duplicate[] = {7, 7};
    assert(bk_build(h, 2, duplicate, base) == BK_E_EXISTS);
    check(h, query, NULL, NULL, 0);
    assert(bk_build_tagged(h, 2, ids, base, tags) == BK_OK);
    check(h, query, ids, (float[]){cosine ? 0 : 4, cosine ? 0.4f : 16}, 2);

    float added[] = {3, 0};
    assert(bk_add(h, 20, added) == BK_OK);
    added[0] = -1; // The adapter must have copied the vector.
    check(h, query, (uint64_t[]){cosine ? 7 : 20, cosine ? 20 : 7, 42},
          (float[]){0, cosine ? 0 : 4, cosine ? 0.4f : 16}, 3);
    assert(bk_update(h, 7, (float[]){-3, 0}) == BK_OK);
    check(h, query, (uint64_t[]){20, 42, 7},
          (float[]){0, cosine ? 0.4f : 16, cosine ? 2 : 36}, 3);

    // The updated row is farthest overall but still nearest within its tag.
    uint64_t found;
    float score;
    uint32_t n;
    assert(bk_search_filtered(h, query, 1, 1, 1, &found, &score, &n) == BK_OK);
    assert(n == 1 && found == 7 && score == (cosine ? 2 : 36));
    assert(bk_remove(h, 7) == BK_OK);
    check(h, query, (uint64_t[]){20, 42}, (float[]){0, cosine ? 0.4f : 16}, 2);
    assert(bk_update(h, 7, query) == BK_E_NOT_FOUND);
    assert(bk_add_tagged(h, 7, (float[]){0, 3}, 2) == BK_OK);
    assert(bk_search_filtered(h, query, 1, 1, 1, &found, &score, &n) == BK_OK);
    assert(n == 0);
    check(h, query, (uint64_t[]){20, 42, 7},
          (float[]){0, cosine ? 0.4f : 16, cosine ? 1 : 18}, 3);
    assert(bk_close(h) == BK_OK);
}

static void check_boundaries(void) {
    sqlite3 *db = NULL;
    assert(sqlite3_open("", &db) == SQLITE_OK);
    const int limit = sqlite3_limit(db, SQLITE_LIMIT_LENGTH, -1);
    assert(sqlite3_close(db) == SQLITE_OK);
    bk_index *h = NULL;
    assert(bk_open(limit / sizeof(float), BK_METRIC_L2, NULL, 1, &h) == BK_E_ARG);
    assert(!h);

    assert(bk_open(2, BK_METRIC_COSINE, NULL, 1, &h) == BK_OK);
    const float query[] = {1, 0};
    const uint64_t outside = (uint64_t)INT64_MAX + 1;
    assert(bk_add(h, outside, query) == BK_E_ARG);
    assert(bk_update(h, outside, query) == BK_E_ARG);
    assert(bk_remove(h, outside) == BK_E_ARG);
    assert(bk_add(h, INT64_MAX, (float[]){3, 3}) == BK_OK);
    assert(bk_add(h, 1, (float[]){1, 1}) == BK_OK);

    // Both vectors have the same float32 distance. The smaller id wins at k=1.
    uint64_t ids[2];
    float scores[2];
    uint32_t n;
    assert(bk_search(h, query, 2, 1, ids, scores, &n) == BK_OK);
    assert(n == 2 && scores[0] == scores[1] && ids[0] == 1 && ids[1] == INT64_MAX);
    assert(bk_search(h, query, 1, 1, ids, scores, &n) == BK_OK);
    assert(n == 1 && ids[0] == 1);
    assert(bk_close(h) == BK_OK);
}

int main(void) {
    check_boundaries();
    replay(BK_METRIC_L2);
    replay(BK_METRIC_COSINE);
    puts("SQLite exact smoke passed for squared L2 and cosine");
}
