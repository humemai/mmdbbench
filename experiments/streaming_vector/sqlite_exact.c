#include "bakeoff.h"

#include <float.h>
#include <math.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct bk_index {
    sqlite3 *db;
    uint32_t dim;
    int metric;
    int populated;
    const char *error;
};

static _Thread_local const char *open_error;
static const char insert_sql[] = "INSERT INTO vectors(id,v,tag) VALUES(?1,?2,?3)";

uint32_t bk_abi_version(void) { return BK_ABI_VERSION; }

const char *bk_capabilities(void) {
    return "{\"name\":\"sqlite-exact\",\"version\":\"SQLite headers " SQLITE_VERSION "\","
           "\"commit\":\"\",\"license\":\"blessing\",\"language\":\"c\","
           "\"metrics\":[\"l2\",\"cosine\"],\"code_widths\":[32],"
           "\"rerank\":\"exact fp32 scan\",\"vectors\":\"disk\",\"borrows_vectors\":false,"
           "\"native_update\":true,\"native_delete\":true,"
           "\"delete_note\":\"SQL DELETE, pages available for reuse\","
           "\"filters\":true,\"maintain\":false,\"maintain_concurrent\":false,"
           "\"persist\":false,\"effort_name\":\"fixed full scan\",\"effort_grid\":[1],"
           "\"effort_auto\":true,\"abi\":1}";
}

const char *bk_last_error(bk_index *h) {
    const char *message = h ? h->error : open_error;
    return message ? message : "";
}

static int fail(bk_index *h, int code, const char *message) {
    if (h)
        h->error = message;
    else
        open_error = message;
    return code;
}

static int valid_vector(const bk_index *h, const float *v) {
    if (!v) return 0;
    int nonzero = 0;
    for (uint32_t i = 0; i < h->dim; ++i) {
        if (!isfinite(v[i])) return 0;
        if (v[i] != 0) nonzero = 1;
    }
    return nonzero || h->metric == BK_METRIC_L2;
}

static void distance(sqlite3_context *ctx, int argc, sqlite3_value **args) {
    (void)argc;
    const bk_index *h = sqlite3_user_data(ctx);
    const unsigned char *a = sqlite3_value_blob(args[0]);
    const unsigned char *b = sqlite3_value_blob(args[1]);
    if (!a || !b || sqlite3_value_bytes(args[0]) != (int)(h->dim * sizeof(float)) ||
        sqlite3_value_bytes(args[1]) != (int)(h->dim * sizeof(float))) {
        sqlite3_result_error(ctx, "invalid vector blob", -1);
        return;
    }
    double sum = 0, aa = 0, bb = 0;
    for (uint32_t i = 0; i < h->dim; ++i) {
        // SQLite does not guarantee float alignment for a BLOB.
        float x, y;
        memcpy(&x, a + i * sizeof(float), sizeof(float));
        memcpy(&y, b + i * sizeof(float), sizeof(float));
        if (h->metric == BK_METRIC_L2) {
            double diff = (double)x - y;
            sum += diff * diff;
        } else {
            sum += (double)x * y;
            aa += (double)x * x;
            bb += (double)y * y;
        }
    }
    double d = h->metric == BK_METRIC_L2 ? sum : 1 - sum / sqrt(aa * bb);
    // Rank at the precision returned by the ABI, including ties at the top-k boundary.
    sqlite3_result_double(ctx, (float)fmin(FLT_MAX, fmax(0, d)));
}

static int check_params(sqlite3 *db, const char *json) {
    if (!json || !*json) return BK_OK;
    sqlite3_stmt *stmt = NULL;
    int rc = sqlite3_prepare_v2(db,
        "SELECT CASE WHEN json_valid(?1) THEN json_type(?1) = 'object' ELSE 0 END",
        -1, &stmt, NULL);
    if (rc == SQLITE_OK) rc = sqlite3_bind_text(stmt, 1, json, -1, SQLITE_STATIC);
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt);
    int result = BK_E_INTERNAL;
    if (rc == SQLITE_ROW) result = sqlite3_column_int(stmt, 0) ? BK_OK : BK_E_ARG;
    sqlite3_finalize(stmt);
    return result;
}

int bk_open(uint32_t dim, int metric, const char *json, uint32_t threads, bk_index **out) {
    if (!out || !dim || !threads ||
        (metric != BK_METRIC_L2 && metric != BK_METRIC_COSINE))
        return fail(NULL, BK_E_ARG, "invalid open arguments");

    bk_index *h = calloc(1, sizeof(*h));
    if (!h) return fail(NULL, BK_E_INTERNAL, "allocation failed");
    h->dim = dim;
    h->metric = metric;
    // An empty filename gives each handle its own disposable SQLite database.
    int rc = sqlite3_open("", &h->db);
    int result = rc == SQLITE_OK ? check_params(h->db, json) : BK_E_INTERNAL;
    if (result == BK_OK) {
        // The limit covers the full record. Allow 10 bytes for its header and 6 for a uint32 tag.
        // The INTEGER PRIMARY KEY aliases the rowid and has no payload in the record.
        const int row_overhead = 16;
        const int limit = sqlite3_limit(h->db, SQLITE_LIMIT_LENGTH, -1);
        if (limit <= row_overhead || dim > (limit - row_overhead) / sizeof(float))
            result = BK_E_ARG;
    }
    if (result == BK_OK) {
        rc = sqlite3_create_function_v2(h->db, "distance", 2, SQLITE_UTF8 | SQLITE_DETERMINISTIC,
                                        h, distance, NULL, NULL, NULL);
        if (rc == SQLITE_OK)
            rc = sqlite3_exec(h->db, "CREATE TABLE vectors(id INTEGER PRIMARY KEY, "
                              "tag INTEGER NOT NULL, v BLOB NOT NULL)", NULL, NULL, NULL);
        if (rc != SQLITE_OK) result = BK_E_INTERNAL;
    }
    if (result != BK_OK) {
        bk_close(h);
        return fail(NULL, result, result == BK_E_ARG ? "invalid parameters" : "SQLite initialization failed");
    }
    *out = h;
    return BK_OK;
}

int bk_close(bk_index *h) {
    if (h) {
        sqlite3_close(h->db);
        free(h);
    }
    return BK_OK;
}

static int insert(bk_index *h, sqlite3_stmt *stmt, uint64_t id, const float *v, uint32_t tag) {
    if (id > INT64_MAX || !valid_vector(h, v))
        return fail(h, BK_E_ARG, "invalid id or vector");
    int rc = sqlite3_bind_int64(stmt, 1, (sqlite3_int64)id);
    if (rc == SQLITE_OK) rc = sqlite3_bind_blob(stmt, 2, v, h->dim * sizeof(float), SQLITE_STATIC);
    if (rc == SQLITE_OK) rc = sqlite3_bind_int64(stmt, 3, tag);
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt);
    sqlite3_reset(stmt);
    sqlite3_clear_bindings(stmt);
    if (rc == SQLITE_CONSTRAINT) return fail(h, BK_E_EXISTS, "id already live");
    if (rc != SQLITE_DONE) return fail(h, BK_E_INTERNAL, "SQLite insert failed");
    return BK_OK;
}

static int build(bk_index *h, uint64_t n, const uint64_t *ids, const float *vs, const uint32_t *tags) {
    if (!h || (n && (!ids || !vs || n > SIZE_MAX / sizeof(float) / h->dim)))
        return fail(h, BK_E_ARG, "invalid build arguments");
    if (!n) return BK_OK;
    if (h->populated) return fail(h, BK_E_STATE, "handle already populated");
    sqlite3_stmt *stmt = NULL;
    int rc = sqlite3_prepare_v2(h->db, insert_sql, -1, &stmt, NULL);
    if (rc != SQLITE_OK) return fail(h, BK_E_INTERNAL, "SQLite prepare failed");
    if (sqlite3_exec(h->db, "BEGIN", NULL, NULL, NULL) != SQLITE_OK) {
        sqlite3_finalize(stmt);
        return fail(h, BK_E_INTERNAL, "SQLite begin failed");
    }
    int result = BK_OK;
    for (uint64_t i = 0; i < n && result == BK_OK; ++i)
        result = insert(h, stmt, ids[i], vs + i * h->dim, tags ? tags[i] : 0);
    sqlite3_finalize(stmt);
    if (sqlite3_exec(h->db, result == BK_OK ? "COMMIT" : "ROLLBACK", NULL, NULL, NULL) != SQLITE_OK)
        return fail(h, BK_E_INTERNAL, "SQLite transaction failed");
    if (result == BK_OK) h->populated = 1;
    return result;
}

int bk_build(bk_index *h, uint64_t n, const uint64_t *ids, const float *vs) {
    return build(h, n, ids, vs, NULL);
}

int bk_build_tagged(bk_index *h, uint64_t n, const uint64_t *ids, const float *vs, const uint32_t *tags) {
    if (n && !tags) return fail(h, BK_E_ARG, "missing tags");
    return build(h, n, ids, vs, tags);
}

int bk_add_tagged(bk_index *h, uint64_t id, const float *v, uint32_t tag) {
    if (!h) return fail(h, BK_E_ARG, "missing handle");
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(h->db, insert_sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(h, BK_E_INTERNAL, "SQLite prepare failed");
    int result = insert(h, stmt, id, v, tag);
    sqlite3_finalize(stmt);
    if (result == BK_OK) h->populated = 1;
    return result;
}

int bk_add(bk_index *h, uint64_t id, const float *v) {
    return bk_add_tagged(h, id, v, 0);
}

static int change(bk_index *h, uint64_t id, const float *v) {
    if (!h || id > INT64_MAX || (v && !valid_vector(h, v)))
        return fail(h, BK_E_ARG, "invalid id or vector");
    const char *sql = v ? "UPDATE vectors SET v=?2 WHERE id=?1" : "DELETE FROM vectors WHERE id=?1";
    sqlite3_stmt *stmt = NULL;
    int rc = sqlite3_prepare_v2(h->db, sql, -1, &stmt, NULL);
    if (rc == SQLITE_OK) rc = sqlite3_bind_int64(stmt, 1, (sqlite3_int64)id);
    if (rc == SQLITE_OK && v) rc = sqlite3_bind_blob(stmt, 2, v, h->dim * sizeof(float), SQLITE_STATIC);
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) return fail(h, BK_E_INTERNAL, "SQLite write failed");
    if (!sqlite3_changes(h->db)) return fail(h, BK_E_NOT_FOUND, "id not live");
    return BK_OK;
}

int bk_update(bk_index *h, uint64_t id, const float *v) {
    if (!v) return fail(h, BK_E_ARG, "missing vector");
    return change(h, id, v);
}

int bk_remove(bk_index *h, uint64_t id) {
    return change(h, id, NULL);
}

static int search(bk_index *h, const float *query, uint32_t k, double effort, const uint32_t *tag,
                  uint64_t *ids, float *distances, uint32_t *n) {
    if (!h || !k || !isfinite(effort) || !ids || !distances || !n || !valid_vector(h, query))
        return fail(h, BK_E_ARG, "invalid search arguments");

    // SQLite applies the tag predicate before ranking and LIMIT.
    const char *sql = tag
        ? "SELECT id, distance(v,?1) AS d FROM vectors WHERE tag=?3 ORDER BY d,id LIMIT ?2"
        : "SELECT id, distance(v,?1) AS d FROM vectors ORDER BY d,id LIMIT ?2";
    sqlite3_stmt *stmt = NULL;
    int rc = sqlite3_prepare_v2(h->db, sql, -1, &stmt, NULL);
    if (rc == SQLITE_OK) rc = sqlite3_bind_blob(stmt, 1, query, h->dim * sizeof(float), SQLITE_STATIC);
    if (rc == SQLITE_OK) rc = sqlite3_bind_int64(stmt, 2, k);
    if (rc == SQLITE_OK && tag) rc = sqlite3_bind_int64(stmt, 3, *tag);
    uint32_t count = 0;
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt);
    while (rc == SQLITE_ROW) {
        ids[count] = (uint64_t)sqlite3_column_int64(stmt, 0);
        distances[count++] = (float)sqlite3_column_double(stmt, 1);
        rc = sqlite3_step(stmt);
    }
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) return fail(h, BK_E_INTERNAL, "SQLite search failed");
    *n = count;
    return BK_OK;
}

int bk_search(bk_index *h, const float *query, uint32_t k, double effort,
              uint64_t *ids, float *distances, uint32_t *n) {
    return search(h, query, k, effort, NULL, ids, distances, n);
}

int bk_search_filtered(bk_index *h, const float *query, uint32_t k, double effort, uint32_t tag,
                       uint64_t *ids, float *distances, uint32_t *n) {
    return search(h, query, k, effort, &tag, ids, distances, n);
}

int bk_stats(bk_index *h, char *buf, size_t cap, size_t *needed) {
    static const char stats[] = "{\"threads\":1,\"code_bits\":32}";
    if (!h || !needed) return fail(h, BK_E_ARG, "invalid stats arguments");
    *needed = sizeof(stats);
    if (!buf || cap < *needed) return fail(h, BK_E_ARG, "stats buffer too small");
    memcpy(buf, stats, *needed);
    return BK_OK;
}

int bk_maintain(bk_index *h, uint64_t budget_us, uint32_t *did_work) {
    (void)budget_us;
    if (!h || !did_work) return fail(h, BK_E_ARG, "invalid maintenance arguments");
    *did_work = 0;
    return BK_OK;
}

int bk_save(bk_index *h, const char *path) {
    if (!h || !path) return fail(h, BK_E_ARG, "missing handle or path");
    return fail(h, BK_E_UNSUPPORTED, "disposable database");
}

int bk_load(const char *path, uint32_t dim, int metric, const char *json, uint32_t threads, bk_index **out) {
    (void)dim;
    (void)metric;
    (void)json;
    (void)threads;
    if (!path || !out) return fail(NULL, BK_E_ARG, "missing path or output");
    return fail(NULL, BK_E_UNSUPPORTED, "disposable database");
}
