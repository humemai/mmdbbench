| cell (lane scale workload class column) | ArcadeDB arm: ratio vs best (src, n reps) | best comparator (n) | vs peer topology | recall-matched | vs median, rank | same-campaign (dev pin) ratio | class |
|---|---|---|---|---|---|---|---|
| e2 e2 hybr rel graph-filtered search p50 ms | e2 0.90 (ove, n3); e2_server 2.24 (ove, n3) | pg_age_e2 (n5) | 0.00; 2.24 | - | 0.11-0.28, rank 1 of 8/2 of 8 | 5.46; 7.81 | c |
| e2 e2_500k hybr rel graph-filtered search p50 ms | e2 1.25 (ove, n3); e2_server 2.25 (ove, n3) | pg_age_e2 (n5) | 2.25 | - | 0.04-0.06, rank 2 of 7 | 6.83; 8.75 | c |
| l1tpc tpch1 olap rel Q1 p50 ms (H) | embedded 162.27 (ove, n3); server 152.44 (ove, n3) | duckdb (n5) | 162.27; 8.53 | - | 0.79-0.84, rank 4 of 8 | 738.42; 745.00 | b |
| l1tpc tpch1 olap rel Q1 p99 ms | embedded 156.02 (ove, n3); server 147.11 (ove, n3) | duckdb (n5) | 156.02; 7.89 | - | 0.79-0.84, rank 4 of 8 | 709.22; 736.42 | b |
| l1tpc tpch1 olap rel Q6 p50 ms | embedded 77.85 (ove, n3); server 58.85 (ove, n3) | duckdb (n5) | 77.85; 4.17 | - | 0.32-0.43, rank 4 of 8 | 111.94; 112.06 | b |
| l1tpc tpch1 olap rel top parts p50 ms | embedded 38.05 (ove, n3); server 37.67 (ove, n3) | duckdb (n5) | 38.05; 3.32 | - | 0.85-0.86, rank 3 of 8/4 of 8 | 155.20; 161.30 | b |
| l1tpc tpch1 olap rel ship mode p50 ms | embedded 69.99 (ove, n3); server 68.35 (ove, n3) | duckdb (n5) | 69.99; 1.88 | - | 0.29-0.30, rank 3 of 8 | 717.70; 756.77 | b |
| l1tpc tpch1 olap rel by month p50 ms | embedded 20.43 (ove, n3); server 19.96 (ove, n3) | duckdb (n5) | 20.43; 2.17 | - | 0.40-0.41, rank 3 of 8 | 145.65; 153.68 | b |
| l1tpc tpch1 olap rel cold first query ms | embedded 202.13 (ove, n3); server 178.84 (ove, n3) | duckdb (n5) | 202.13; 8.68 | - | 0.89-1.01, rank 4 of 8/5 of 8 | 819.09; 837.99 | c |
| l1tpc tpch1 olap rel ingest documents/s | embedded 2.53 (ove, n3); server 6.92 (ove, n3) | duckdb (n5) | 2.53; 3.07 | - | 0.50-1.36, rank 4 of 8/6 of 8 | 10.53; 14.17 | b+c |
| l1tpc tpch1 olap rel ingest total s | embedded 2.53 (ove, n3); server 6.92 (ove, n3) | duckdb (n5) | 2.53; 3.07 | - | 0.50-1.36, rank 4 of 8/6 of 8 | 10.53; 14.17 | b+c |
| l1tpc tpch1 olap rel ingest s | embedded 2.00 (ove, n3); server 6.45 (ove, n3) | duckdb (n5) | 2.00; 3.01 | - | 0.46-1.48, rank 2 of 8/6 of 8 | 10.03; 13.69 | b+c |
| l1tpc tpch1 olap rel index s | embedded 39.75 (ove, n3); server 38.06 (ove, n3) | surrealdb_tpc_server (n5) | 38.06 | - | 4.32-4.51, rank 3 of 4 | 38.56; 38.75 | a |
| l1tpc tpch10 olap rel Q1 p50 ms (H) | embedded 4013.80 (old, n5); server 4070.71 (old, n5) | duckdb (n5) | 4013.80; 247.19 | - | 32.09-32.54, rank 6 of 6 | 4013.80; 4070.71 | b |
| l1tpc tpch10 olap rel Q1 p99 ms | embedded 3878.11 (old, n5); server 3933.10 (old, n5) | duckdb (n5) | 3878.11; 195.73 | - | 30.58-31.01, rank 6 of 6 | 3878.11; 3933.10 | b |
| l1tpc tpch10 olap rel Q6 p50 ms | embedded 1361.75 (old, n5); server 1376.67 (old, n5) | duckdb (n5) | 1361.75; 112.16 | - | 20.91-21.13, rank 6 of 6 | 1361.75; 1376.67 | b |
| l1tpc tpch10 olap rel top parts p50 ms | embedded 175.68 (old, n5); server 181.75 (old, n5) | duckdb (n5) | 175.68; 15.12 | - | 3.92-4.06, rank 5 of 6 | 175.68; 181.75 | b |
| l1tpc tpch10 olap rel ship mode p50 ms | embedded 1648.64 (old, n5); server 1736.08 (old, n5) | duckdb (n5) | 1648.64; 23.87 | - | 5.58-5.87, rank 6 of 6 | 1648.64; 1736.08 | b |
| l1tpc tpch10 olap rel by month p50 ms | embedded 178.27 (old, n5); server 187.72 (old, n5) | duckdb (n5) | 178.27; 20.71 | - | 5.78-6.09, rank 6 of 6 | 178.27; 187.72 | b |
| l1tpc tpch10 olap rel cold first query ms | embedded 4060.47 (old, n5); server 4118.04 (old, n5) | duckdb (n5) | 4060.47; 57.99 | - | 22.15-22.46, rank 6 of 6 | 4060.47; 4118.04 | c |
| l1tpc tpch10 olap rel ingest documents/s | embedded 9.97 (old, n5); server 13.34 (old, n5) | duckdb (n5) | 9.97; 6.06 | - | 4.53-6.06, rank 6 of 6 | 9.97; 13.34 | b+c |
| l1tpc tpch10 olap rel ingest total s | embedded 9.97 (old, n5); server 13.34 (old, n5) | duckdb (n5) | 9.97; 6.06 | - | 4.53-6.06, rank 6 of 6 | 9.97; 13.34 | b+c |
| l1tpc tpch10 olap rel ingest s | embedded 9.50 (old, n5); server 12.85 (old, n5) | duckdb (n5) | 9.50; 6.10 | - | 4.46-6.03, rank 6 of 6 | 9.50; 12.85 | b+c |
| l1tpc tpch10 olap rel index s | embedded 5.02 (old, n5); server 5.11 (old, n5) | postgres (n5) | 5.11 | - | 1.52-1.55, rank 2 of 3 | 5.02; 5.11 | a |
| l1tpc tpch1 oltp rel new-order p50 ms (H) | embedded 9.67 (ove, n3); server 23.50 (ove, n3) | sqlite (n5) | 9.67; 3.36 | - | 0.24-0.58, rank 3 of 8/4 of 8 | 38.17; 100.67 | c |
| l1tpc tpch1 oltp str new-order p50 ms (H) | embedded 3.67 (ove, n3); server 3.97 (ove, n3) | postgres (n5) | 3.44; 3.97 | - | 0.99-1.08, rank 4 of 8/5 of 8 | 3.82; 4.76 | c |
| l1tpc tpch1 oltp rel new-order p99 ms | embedded 7.56 (ove, n3); server 18.96 (ove, n3) | sqlite (n5) | 7.56; 4.10 | - | 0.24-0.61, rank 4 of 8 | 33.33; 88.26 | c |
| l1tpc tpch1 oltp rel payment p50 ms | embedded 7.90 (ove, n3); server 22.70 (ove, n3) | sqlite (n5) | 7.90; 2.84 | - | 0.17-0.50, rank 2 of 8/4 of 8 | 19.60; 89.00 | c |
| l1tpc tpch1 oltp str payment p50 ms | embedded 3.23 (ove, n3); server 3.67 (ove, n3) | sqlite (n5) | 3.23; 3.06 | - | 0.95-1.07, rank 4 of 8/5 of 8 | 3.37; 4.16 | c |
| l1tpc tpch1 oltp rel insert p50 ms | embedded 6.00 (ove, n3); server 22.33 (ove, n3) | sqlite (n5) | 6.00; 3.12 | - | 0.45-1.68, rank 2 of 8/5 of 8 | 17.17; 115.33 | c |
| l1tpc tpch1 oltp str insert p50 ms | embedded 3.15 (ove, n3); server 3.60 (ove, n3) | sqlite (n5) | 3.15; 2.65 | - | 0.95-1.09, rank 4 of 8/5 of 8 | 3.18; 4.05 | c |
| l1tpc tpch1 oltp rel read p50 ms | embedded 11.50 (ove, n3); server 61.00 (ove, n3) | sqlite (n5) | 11.50; 3.05 | - | 0.25-1.33, rank 2 of 8/5 of 8 | 15.00; 300.00 | c |
| l1tpc tpch1 oltp str read p50 ms | embedded 4.75 (ove, n3); server 28.00 (ove, n3) | sqlite (n5) | 4.75; 2.60 | - | 0.22-1.29, rank 2 of 8/5 of 8 | 6.50; 161.25 | c |
| l1tpc tpch1 oltp rel update p50 ms | embedded 5.33 (ove, n3); server 22.83 (ove, n3) | sqlite (n5) | 5.33; 2.98 | - | 0.28-1.20, rank 2 of 8/5 of 8 | 14.33; 107.00 | c |
| l1tpc tpch1 oltp str update p50 ms | embedded 3.16 (ove, n3); server 3.58 (ove, n3) | sqlite (n5) | 3.16; 2.50 | - | 0.95-1.07, rank 4 of 8/6 of 8 | 3.19; 4.04 | c |
| l1tpc tpch1 oltp rel delete p50 ms | embedded 14.20 (ove, n3); server 31.20 (ove, n3) | sqlite (n5) | 14.20; 4.00 | - | 0.62-1.36, rank 3 of 8/5 of 8 | 37.20; 156.00 | c |
| l1tpc tpch1 oltp str delete p50 ms | embedded 3.31 (ove, n3); server 3.71 (ove, n3) | sqlite (n5) | 3.31; 2.75 | - | 0.99-1.11, rank 4 of 8/6 of 8 | 3.41; 4.23 | c |
| l1tpc tpch1 oltp rel OLTP ops/s | embedded 2.09 (ove, n3); server 5.92 (ove, n3) | sqlite (n5) | 2.09; 3.30 | - | 0.20-0.56, rank 3 of 8/4 of 8 | 8.20; 23.90 | c |
| l1tpc tpch1 oltp rel cold first query ms | embedded 1101.63 (ove, n3); server 367.09 (ove, n3) | sqlite (n5) | 1101.63; 24.33 | - | 9.62-28.87, rank 8 of 8 | 1611.86; 462.81 | c |
| l1tpc tpch1 oltp rel ingest documents/s | embedded 2.52 (ove, n3); server 7.16 (ove, n3) | duckdb (n5) | 2.52; 3.12 | - | 0.49-1.39, rank 4 of 8/6 of 8 | 10.96; 14.79 | b+c |
| l1tpc tpch1 oltp rel ingest total s | embedded 2.52 (ove, n3); server 7.16 (ove, n3) | duckdb (n5) | 2.52; 3.12 | - | 0.49-1.39, rank 4 of 8/6 of 8 | 10.96; 14.79 | b+c |
| l1tpc tpch1 oltp rel ingest s | embedded 2.02 (ove, n3); server 6.66 (ove, n3) | duckdb (n5) | 2.02; 3.05 | - | 0.44-1.47, rank 2 of 8/6 of 8 | 10.46; 14.30 | b+c |
| l1tpc tpch1 oltp rel index s | embedded 43.79 (ove, n3); server 44.07 (ove, n3) | surrealdb_tpc_server (n5) | 44.07 | - | 4.32-4.35, rank 3 of 4 | 43.43; 44.43 | a |
| l1tpc tpch10 oltp rel new-order p50 ms (H) | embedded 9.83 (ove, n3); server 26.50 (ove, n3) | sqlite (n5) | 9.83; 3.53 | - | 0.07-0.18, rank 3 of 7 | 37.58; 110.33 | c |
| l1tpc tpch10 oltp str new-order p50 ms (H) | embedded 3.35 (ove, n3); server 3.73 (ove, n3) | sqlite (n5) | 3.35; 3.23 | - | 1.02-1.13, rank 4 of 7 | 2.90; 3.37 | c |
| l1tpc tpch10 oltp rel new-order p99 ms | embedded 12.26 (ove, n3); server 30.68 (ove, n3) | sqlite (n5) | 12.26; 3.64 | - | 0.09-0.23, rank 3 of 7 | 48.37; 128.32 | c |
| l1tpc tpch10 oltp rel payment p50 ms | embedded 7.60 (ove, n3); server 33.30 (ove, n3) | sqlite (n5) | 7.60; 3.92 | - | 0.05-0.22, rank 2 of 7/3 of 7 | 17.60; 85.30 | c |
| l1tpc tpch10 oltp str payment p50 ms | embedded 3.22 (ove, n3); server 3.67 (ove, n3) | sqlite (n5) | 3.22; 2.97 | - | 0.98-1.12, rank 4 of 7 | 3.31; 4.11 | c |
| l1tpc tpch10 oltp rel insert p50 ms | embedded 5.83 (ove, n3); server 26.33 (ove, n3) | sqlite (n5) | 5.83; 3.76 | - | 0.12-0.53, rank 2 of 7/4 of 7 | 16.00; 121.83 | c |
| l1tpc tpch10 oltp str insert p50 ms | embedded 3.10 (ove, n3); server 3.54 (ove, n3) | sqlite (n5) | 3.10; 2.54 | - | 1.17-1.34, rank 4 of 7 | 3.14; 3.98 | c |
| l1tpc tpch10 oltp rel read p50 ms | embedded 11.00 (ove, n3); server 63.00 (ove, n3) | sqlite (n5) | 11.00; 3.15 | - | 0.19-1.09, rank 2 of 7/4 of 7 | 16.00; 310.00 | c |
| l1tpc tpch10 oltp str read p50 ms | embedded 6.33 (ove, n3); server 36.67 (ove, n3) | sqlite (n5) | 6.33; 2.29 | - | 0.17-0.96, rank 2 of 7/4 of 7 | 9.33; 218.67 | c |
| l1tpc tpch10 oltp rel update p50 ms | embedded 6.20 (ove, n3); server 28.20 (ove, n3) | sqlite (n5) | 6.20; 3.20 | - | 0.09-0.43, rank 2 of 7/4 of 7 | 16.60; 127.00 | c |
| l1tpc tpch10 oltp str update p50 ms | embedded 3.18 (ove, n3); server 3.59 (ove, n3) | sqlite (n5) | 3.18; 2.56 | - | 1.20-1.35, rank 4 of 7/5 of 7 | 3.18; 4.06 | c |
| l1tpc tpch10 oltp rel delete p50 ms | embedded 13.80 (ove, n3); server 39.00 (ove, n3) | sqlite (n5) | 13.80; 5.00 | - | 0.22-0.63, rank 3 of 7/4 of 7 | 36.80; 163.60 | c |
| l1tpc tpch10 oltp str delete p50 ms | embedded 3.26 (ove, n3); server 3.63 (ove, n3) | sqlite (n5) | 3.26; 2.83 | - | 1.23-1.37, rank 4 of 7/5 of 7 | 3.40; 4.21 | c |
| l1tpc tpch10 oltp rel OLTP ops/s | embedded 3.42 (ove, n3); server 11.03 (ove, n3) | sqlite (n5) | 3.42; 3.76 | - | 0.12-0.38, rank 3 of 7 | 11.90; 37.29 | c |
| l1tpc tpch10 oltp rel cold first query ms | embedded 52.65 (ove, n3); server 22.96 (ove, n3) | postgres (n5) | 41.21; 22.96 | - | 10.01-22.95, rank 7 of 7 | 157.26; 32.06 | c |
| l1tpc tpch10 oltp rel ingest documents/s | embedded 2.75 (ove, n3); server 7.77 (ove, n3) | duckdb (n5) | 2.75; 3.42 | - | 0.88-2.48, rank 4 of 7/6 of 7 | 10.62; 13.85 | b+c |
| l1tpc tpch10 oltp rel ingest total s | embedded 2.75 (ove, n3); server 7.77 (ove, n3) | duckdb (n5) | 2.75; 3.42 | - | 0.75-2.12, rank 4 of 7/6 of 7 | 10.62; 13.85 | b+c |
| l1tpc tpch10 oltp rel ingest s | embedded 2.24 (ove, n3); server 7.28 (ove, n3) | duckdb (n5) | 2.24; 3.34 | - | 0.67-2.16, rank 4 of 7/6 of 7 | 10.13; 13.35 | b+c |
| l1tpc tpch10 oltp rel index s | embedded 439.07 (ove, n3); server 445.79 (ove, n3) | surrealdb_tpc_server (n5) | 445.79 | - | 5.14-5.22, rank 3 of 4 | 424.50; 436.36 | a |
| l2 sf1 oltp rel point p99 ms | embedded 0.37 (new, n3); server 4.17 (new, n3) | surrealdb (n3) | 0.37; 2.28 | - | 0.12-1.32, rank 1 of 9/7 of 9 | 3.09; 6.27 | c |
| l2 sf1 oltp rel 2-hop p50 ms | embedded 2.33 (new, n3); server 2.66 (new, n3) | memgraph (n3) | 0.80; 2.66 | - | 0.37-0.42, rank 4 of 9 | 0.32; 0.65 | c |
| l2 sf1 oltp rel 3-hop filtered p50 ms | embedded 4.32 (new, n3); server 4.33 (new, n3) | ladybug (n3) | 4.32; 2.87 | - | 0.42, rank 5 of 9 | 1.69; 2.00 | c |
| l2 sf1 oltp rel insert p50 ms | embedded 2.00 (new, n3); server 4.67 (new, n3) | memgraph (n3) | 1.33; 4.67 | - | 0.82-1.92, rank 4 of 9/6 of 9 | 0.05; 0.12 | b+c |
| l2 sf1 oltp rel update p50 ms | embedded 0.59 (new, n3); server 2.09 (new, n3) | mongodb (n3) | 0.55; 2.09 | - | 0.42-1.50, rank 1 of 9/6 of 9 | 0.02; 0.09 | b+c |
| l2 sf1 oltp str update p50 ms | embedded 1.93 (new, n3); server 2.17 (new, n3) | mongodb (n3) | 0.95; 2.17 | - | 0.92-1.04, rank 3 of 9/7 of 9 | 0.95; 1.17 | b+c |
| l2 sf1 oltp rel delete p50 ms | embedded 2.45 (new, n3); server 4.87 (new, n3) | memgraph (n3) | 1.53; 4.87 | - | 0.71-1.41, rank 4 of 9/6 of 9 | 0.05; 0.10 | b+c |
| l2 sf1 oltp rel cold first query ms | embedded 361.89 (new, n3); server 397.04 (new, n3) | surrealdb (n3) | 361.89; 220.01 | - | 98.63-108.21, rank 9 of 9 | 114.13; 169.17 | c |
| l2 sf1 oltp rel ingest vertices+edges/s | embedded 2.93 (new, n3); server 3.07 (new, n3) | ladybug (n3) | 2.93; 0.95 | - | 0.48-0.50, rank 2 of 9 | 2.14; 7.39 | c |
| l2 sf1 oltp rel ingest total s | embedded 2.93 (new, n3); server 3.07 (new, n3) | ladybug (n3) | 2.93; 0.95 | - | 0.42-0.45, rank 2 of 9 | 2.14; 7.39 | c |
| l2 sf10 oltp rel point p99 ms | embedded 0.74 (new, n3); server 4.93 (new, n3) | surrealdb (n3) | 0.74; 2.17 | - | 0.20-1.35, rank 1 of 9/6 of 9 | 3.22; 5.13 | c |
| l2 sf10 oltp rel 2-hop p50 ms | embedded 2.43 (new, n3); server 2.46 (new, n3) | memgraph (n3) | 1.46; 2.46 | - | 0.37, rank 5 of 9 | 0.36; 0.55 | c |
| l2 sf10 oltp rel 3-hop filtered p50 ms | embedded 5.36 (new, n3); server 5.10 (new, n3) | ladybug (n3) | 5.36; 2.71 | - | 0.35-0.37, rank 5 of 9 | 3.36; 3.57 | c |
| l2 sf10 oltp rel insert p50 ms | embedded 1.76 (new, n3); server 4.12 (new, n3) | memgraph (n3) | 0.96; 4.12 | - | 0.54-1.26, rank 3 of 9/5 of 9 | 0.05; 0.12 | b+c |
| l2 sf10 oltp rel update p50 ms | embedded 0.57 (new, n3); server 2.86 (new, n3) | mongodb (n3) | 0.48; 2.86 | - | 0.37-1.87, rank 1 of 9/6 of 9 | 0.02; 0.09 | b+c |
| l2 sf10 oltp str update p50 ms | embedded 1.99 (new, n3); server 2.16 (new, n3) | mongodb (n3) | 0.97; 2.16 | - | 0.96-1.04, rank 3 of 9/7 of 9 | 1.00; 1.22 | b+c |
| l2 sf10 oltp rel delete p50 ms | embedded 2.33 (new, n3); server 4.34 (new, n3) | memgraph (n3) | 1.15; 4.34 | - | 0.67-1.25, rank 3 of 9/6 of 9 | 0.04; 0.11 | b+c |
| l2 sf10 oltp rel cold first query ms | embedded 280.02 (new, n3); server 501.63 (new, n3) | surrealdb (n3) | 280.02; 274.74 | - | 64.02-114.68, rank 9 of 9 | 87.23; 110.81 | c |
| l2 sf10 oltp rel ingest vertices+edges/s | embedded 2.24 (new, n3); server 2.39 (new, n3) | ladybug (n3) | 2.24; 0.67 | - | 0.31-0.33, rank 2 of 9 | 3.16; 9.88 | c |
| l2 sf10 oltp rel ingest total s | embedded 2.24 (new, n3); server 2.39 (new, n3) | ladybug (n3) | 2.24; 0.67 | - | 0.30-0.32, rank 2 of 9 | 3.16; 9.88 | c |
| l3d deep10m sear rel cold p50 ms (H) | embedded 5.23 (ove, n3); embedded_int8 3.53 (ove, n3); server 6.15 (ove, n3); server_int8 4.55 (ove, n3) | chroma (n5) | 5.23; 3.53; 3.97; 2.94 | 5.23; 3.53; 6.15; 4.55 | 1.09-1.91, rank 7 of 13/9 of 13 | 26.63; 3.89; 30.84; 5.26 | c |
| l3d deep10m sear rel cold p99 ms | embedded 17.30 (ove, n3); embedded_int8 5.28 (ove, n3); server 16.50 (ove, n3); server_int8 6.14 (ove, n3) | chroma (n5) | 17.30; 5.28; 10.71; 3.99 | 17.30; 5.28; 16.50; 6.14 | 1.63-5.35, rank 8 of 13/9 of 13 | 127.73; 5.37; 141.05; 8.09 | c |
| l3d deep10m sear rel ingest s | embedded 15.50 (ove, n3); embedded_int8 15.59 (ove, n3); server 148.30 (ove, n3); server_int8 148.39 (ove, n3) | lancedb (n5) | 15.50; 15.59; 7.14; 7.15 | - | 0.51-4.89, rank 2 of 7/6 of 7 | 21.06; 22.30; 151.80; 152.72 | c |
| l3d deep10m sear rel index s | embedded 4.93 (ove, n3); embedded_int8 4.91 (ove, n3); server 4.83 (ove, n3); server_int8 4.84 (ove, n3) | lancedb (n5) | 4.93; 4.91; 2.15; 2.16 | - | 1.47-1.50, rank 6 of 7 | 6.92; 6.31; 6.80; 6.07 | c |
| l3d deep10m sear rel ingest+index vectors/s | embedded 26.08 (ove, n3); embedded_int8 25.98 (ove, n3); server 40.57 (ove, n3); server_int8 40.76 (ove, n3) | sqlite_vec_int8 (n5) | 26.08; 25.98; 5.78; 5.80 | - | 1.87-2.94, rank 10 of 13/12 of 13 | 36.47; 33.58; 50.77; 47.38 | c |
| l3d deep10m sear rel ingest+index total s | embedded 26.08 (ove, n3); embedded_int8 25.98 (ove, n3); server 40.57 (ove, n3); server_int8 40.77 (ove, n3) | sqlite_vec_int8 (n5) | 26.08; 25.98; 5.78; 5.80 | - | 1.87-2.94, rank 10 of 13/12 of 13 | 36.48; 33.58; 50.78; 47.38 | c |
| l3d small sear rel cold p50 ms (H) | embedded 2.94 (ove, n3); embedded_int8 2.09 (ove, n3); server 3.79 (ove, n3); server_int8 2.96 (ove, n3) | chroma (n5) | 2.94; 2.09; 2.67; 2.08 | 2.94; 2.09; 3.79; 2.96 | 0.78-1.42, rank 6 of 14/9 of 14 | 3.00; 2.09; 4.58; 3.72 | c |
| l3d small sear rel cold p99 ms | embedded 4.30 (ove, n3); embedded_int8 2.46 (ove, n3); server 5.57 (ove, n3); server_int8 3.37 (ove, n3) | chroma (n5) | 4.30; 2.46; 4.18; 2.53 | 4.30; 2.46; 5.57; 3.37 | 0.85-1.93, rank 5 of 14/8 of 14/9 of 14 | 4.66; 2.49; 6.03; 3.90 | c |
| l3d small sear rel after insert p50 ms | embedded 1.42 (ove, n3); embedded_int8 1.46 (ove, n3); server 2.08 (ove, n3); server_int8 2.11 (ove, n3) | chroma (n5) | 1.42; 1.46; 1.47; 1.50 | 1.42; 1.46; 2.08; 2.11 | 0.46-0.69, rank 3 of 14/6 of 14 | 1.38; 1.44; 2.81; 2.63 | c |
| l3d small sear rel after delete p50 ms | embedded 1.12 (ove, n3); embedded_int8 1.30 (ove, n3); server 2.12 (ove, n3); server_int8 2.02 (ove, n3) | chroma (n5) | 1.12; 1.30; 1.53; 1.46 | 1.12; 1.30; 2.12; 2.02 | 0.37-0.70, rank 2 of 14/6 of 14 | 1.17; 1.17; 2.72; 2.69 | c |
| l3d small sear rel insert into index ms/vector | embedded 22.00 (ove, n3); embedded_int8 24.25 (ove, n3); server 23.00 (ove, n3); server_int8 23.25 (ove, n3) | lancedb (n5) | 22.00; 24.25; 1.70; 1.72 | - | 0.31-0.34, rank 6 of 14 | 9.25; 11.00; 25.75; 40.00 | c |
| l3d small sear rel delete from index ms/vector | embedded 74.00 (ove, n3); embedded_int8 74.15 (ove, n3); server 73.46 (ove, n3); server_int8 73.85 (ove, n3) | qdrant (n5) | 38.48; 38.56; 73.46; 73.85 | - | 7.35-7.42, rank 9 of 14 | 363.38; 356.77; 533.08; 534.69 | c |
| l3d small sear rel ingest s | embedded 12.92 (ove, n3); embedded_int8 13.26 (ove, n3); server 54.02 (ove, n3); server_int8 54.49 (ove, n3) | lancedb (n5) | 12.92; 13.26; 3.50; 3.53 | - | 0.65-2.73, rank 2 of 8/6 of 8 | 18.02; 17.92; 98.65; 98.77 | c |
| l3d small sear rel index s | embedded 3.63 (ove, n3); embedded_int8 3.70 (ove, n3); server 3.67 (ove, n3); server_int8 3.69 (ove, n3) | lancedb (n5) | 3.63; 3.70; 2.39; 2.41 | - | 0.85-0.87, rank 4 of 8 | 5.15; 4.68; 4.91; 4.41 | c |
| l3d small sear rel ingest+index vectors/s | embedded 17.19 (ove, n3); embedded_int8 17.52 (ove, n3); server 23.00 (ove, n3); server_int8 23.15 (ove, n3) | sqlite_vec (n5) | 17.19; 17.52; 4.60; 4.63 | - | 1.86-2.51, rank 10 of 14/8 of 14 | 24.29; 22.39; 34.47; 32.16 | c |
| l3d small sear rel ingest+index total s | embedded 17.20 (ove, n3); embedded_int8 17.52 (ove, n3); server 23.01 (ove, n3); server_int8 23.16 (ove, n3) | sqlite_vec (n5) | 17.20; 17.52; 4.60; 4.63 | - | 1.86-2.51, rank 10 of 14/8 of 14 | 24.30; 22.40; 34.49; 32.17 | c |
| l3s medium sear rel p50 ms (H) | embedded 3.45 (ove, n3); embedded_fp32 3.35 (ove, n3); server 3.52 (ove, n3); server_fp32 3.41 (ove, n3) | pgvector (n5) | 3.52; 3.41 | 2.90; 2.82; 2.96; 2.87 | 2.43-2.55, rank 4 of 5 | 6.41; 6.58; 6.61; 6.68 | a+b+c |
| l3s medium sear rel p99 ms | embedded 5.04 (ove, n3); embedded_fp32 5.82 (ove, n3); server 5.17 (ove, n3); server_fp32 5.71 (ove, n3) | qdrant (n5) | 5.17; 5.71 | 5.04; 5.82; 5.17; 5.71 | 2.87-3.32, rank 4 of 5/5 of 5 | 12.32; 12.76; 12.52; 12.62 | a+b+c |
| l3s medium sear rel ingest+index vectors/s | embedded 1.17 (ove, n3); embedded_fp32 1.15 (ove, n3); server 2.64 (ove, n3); server_fp32 2.64 (ove, n3) | milvus (n5) | 2.64; 2.64 | - | 0.47-1.07, rank 2 of 5/3 of 5 | 0.97; 0.96; 2.39; 2.37 | c |
| l3s medium sear rel ingest+index total s | embedded 1.17 (ove, n3); embedded_fp32 1.15 (ove, n3); server 2.64 (ove, n3); server_fp32 2.64 (ove, n3) | milvus (n5) | 2.64; 2.64 | - | 0.41-0.94, rank 2 of 5/3 of 5 | 0.97; 0.96; 2.39; 2.37 | c |
| l3s small sear rel p50 ms (H) | embedded 5.70 (ove, n3); embedded_fp32 5.14 (ove, n3); server 6.21 (ove, n3); server_fp32 5.71 (ove, n3) | pgvector (n5) | 6.21; 5.71 | 2.57; 2.32; 2.81; 2.58 | 1.21-1.47, rank 3 of 5 | 8.76; 8.66; 9.88; 9.81 | a+b+c |
| l3s small sear rel p99 ms | embedded 8.12 (ove, n3); embedded_fp32 7.52 (ove, n3); server 8.66 (ove, n3); server_fp32 8.00 (ove, n3) | pgvector (n5) | 8.66; 8.00 | 4.76; 4.41; 5.08; 4.69 | 1.44-1.66, rank 3 of 5 | 14.82; 14.72; 16.61; 16.00 | a+b+c |
| l3s small sear rel ingest+index vectors/s | embedded 1.03 (ove, n3); embedded_fp32 1.04 (ove, n3); server 2.46 (ove, n3); server_fp32 2.46 (ove, n3) | qdrant (n5) | 2.46; 2.46 | - | 0.59-1.41, rank 2 of 5/3 of 5 | 1.00; 1.01; 2.64; 2.64 | c |
| l3s small sear rel ingest+index total s | embedded 1.03 (ove, n3); embedded_fp32 1.04 (ove, n3); server 2.46 (ove, n3); server_fp32 2.46 (ove, n3) | qdrant (n5) | 2.46; 2.46 | - | 0.43-1.04, rank 2 of 5/3 of 5 | 1.01; 1.01; 2.64; 2.64 | c |
| l3s tiny sear rel p50 ms (H) | embedded 2.31 (ove, n3); embedded_fp32 2.04 (ove, n3); server 2.95 (ove, n3); server_fp32 2.71 (ove, n3) | qdrant (n5) | 2.95; 2.71 | 2.31; 2.04; 2.95; 2.71 | 1.72-2.49, rank 4 of 5 | 4.45; 4.56; 5.58; 5.56 | a+b+c |
| l3s tiny sear rel p99 ms | embedded 11.28 (ove, n3); embedded_fp32 10.12 (ove, n3); server 12.09 (ove, n3); server_fp32 10.32 (ove, n3) | qdrant (n5) | 12.09; 10.32 | 11.28; 10.12; 12.09; 10.32 | 5.67-6.77, rank 5 of 5 | 8.01; 9.93; 8.82; 10.92 | a+b+c |
| l3s tiny sear rel ingest+index vectors/s | embedded 1.07 (ove, n3); embedded_fp32 1.12 (ove, n3); server 2.80 (ove, n3); server_fp32 2.79 (ove, n3) | qdrant (n5) | 2.80; 2.79 | - | 0.49-1.27, rank 2 of 5/3 of 5 | 1.06; 1.08; 3.06; 3.04 | c |
| l3s tiny sear rel ingest+index total s | embedded 1.07 (ove, n3); embedded_fp32 1.12 (ove, n3); server 2.80 (ove, n3); server_fp32 2.79 (ove, n3) | qdrant (n5) | 2.80; 2.79 | - | 0.36-0.93, rank 2 of 5/3 of 5 | 1.06; 1.08; 3.06; 3.04 | c |
| l4 ts100 inge rel newest reading p50 ms (H) | ts_doc 25.01 (ove, n3); ts_doc_server 52.48 (ove, n3); ts_native 14.38 (ove, n3); ts_native_server 47.82 (ove, n3) | sqlite (n5) | 25.01; 9.64; 14.38; 8.78 | - | 0.43-1.58, rank 3 of 9/6 of 9 | 22.05; 71.24; 124.99; 171.30 | c |
| l4 ts100 inge rel newest reading p99 ms | ts_doc 18.18 (ove, n3); ts_doc_server 34.99 (ove, n3); ts_native 82.87 (ove, n3); ts_native_server 58.96 (ove, n3) | sqlite (n5) | 18.18; 1.34; 82.87; 2.26 | - | 0.45-2.04, rank 2 of 9/3 of 9/6 of 9/8 of 9 | 16.37; 39.52; 499.33; 113.03 | c |
| l4 ts100 inge rel 12h aggregate p50 ms | ts_doc 88.33 (ove, n3); ts_doc_server 86.23 (ove, n3); ts_native 1.11 (ove, n3); ts_native_server 0.85 (ove, n3) | questdb (n5) | 27.41; 86.23; 0.34; 0.85 | - | 0.01-1.33, rank 1 of 9/2 of 9/5 of 9 | 1086.49; 1115.87; 2.53; 2.84 | b |
| l4 ts100 inge rel per-host hourly p50 ms | ts_doc 44.92 (ove, n3); ts_doc_server 42.59 (ove, n3); ts_native 88.91 (ove, n3); ts_native_server 85.31 (ove, n3) | questdb (n5) | 27.28; 42.59; 54.00; 85.31 | - | 0.59-1.22, rank 5 of 9 | 504.68; 508.86; 102.51; 92.71 | a+b |
| l4 ts100 inge rel high-usage p50 ms | ts_doc 49.55 (ove, n3); ts_doc_server 13.45 (ove, n3); ts_native 66.47 (ove, n3); ts_native_server 16.95 (ove, n3) | duckdb (n5) | 49.55; 10.38; 66.47; 13.08 | - | 1.38-6.81, rank 6 of 9/7 of 9 | 220.71; 167.47; 87.62; 17.89 | c+d? |
| l4 ts100 inge rel grouped, ordered, limited p50 ms | ts_doc 114.98 (ove, n3); ts_doc_server 120.58 (ove, n3); ts_native 0.77 (ove, n3); ts_native_server 0.93 (ove, n3) | questdb (n5) | 24.80; 120.58; 0.17; 0.93 | - | 0.01-1.58, rank 1 of 9/5 of 9 | 1623.07; 1649.91; 2.91; 3.56 | b |
| l4 ts100 inge rel cold first query ms | ts_doc 123.57 (ove, n3); ts_doc_server 75.08 (ove, n3); ts_native 174.63 (ove, n3); ts_native_server 93.26 (ove, n3) | sqlite (n5) | 123.57; 8.44; 174.63; 10.48 | - | 5.90-13.72, rank 8 of 9 | 120.89; 136.12; 294.51; 170.20 | c |
| l4 ts100 inge rel ingest points/s | ts_doc 21.22 (ove, n3); ts_doc_server 29.29 (ove, n3); ts_native 1.12 (ove, n3); ts_native_server 3.40 (ove, n3) | duckdb (n5) | 21.22; 19.34; 1.12; 2.25 | - | 0.21-5.49, rank 2 of 9/4 of 9/7 of 9 | 47.95; 35.23; 1.09; 3.44 | c |
| l4 ts100 inge rel ingest total s | ts_doc 21.15 (ove, n3); ts_doc_server 29.20 (ove, n3); ts_native 1.11 (ove, n3); ts_native_server 3.39 (ove, n3) | duckdb (n5) | 21.15; 19.32; 1.11; 2.24 | - | 0.17-4.36, rank 2 of 9/4 of 9/7 of 9 | 47.80; 35.13; 1.09; 3.44 | c |
| l4 ts1000 inge rel newest reading p50 ms (H) | ts_doc 48.59 (old, n5); ts_doc_server 90.84 (ove, n3); ts_native 18.45 (ove, n3); ts_native_server 52.55 (ove, n3) | sqlite (n5) | 48.59; 28.36; 18.45; 16.40 | - | 0.50-2.45, rank 3 of 8/5 of 8/7 of 8 | 48.59; 105.50; 185.09; 150.15 | c |
| l4 ts1000 inge rel newest reading p99 ms | ts_doc 26.25 (old, n5); ts_doc_server 40.08 (ove, n3); ts_native 89.59 (ove, n3); ts_native_server 79.26 (ove, n3) | sqlite (n5) | 26.25; 1.88; 89.59; 3.72 | - | 0.68-2.32, rank 3 of 8/5 of 8/8 of 8 | 26.25; 51.52; 101.49; 1283.75 | c |
| l4 ts1000 inge rel 12h aggregate p50 ms | ts_doc 1886.90 (old, n5); ts_doc_server 159.98 (ove, n3); ts_native 0.10 (ove, n3); ts_native_server 0.12 (ove, n3) | questdb (n5) | 1098.41; 159.98; 0.06; 0.12 | - | 0.00-63.18, rank 1 of 8/5 of 8/8 of 8 | 1886.90; 1929.94; 1.17; 1.34 | b |
| l4 ts1000 inge rel per-host hourly p50 ms | ts_doc 731.67 (old, n5); ts_doc_server 71.98 (ove, n3); ts_native 146.47 (ove, n3); ts_native_server 136.33 (ove, n3) | duckdb (n5) | 731.67; 46.45; 146.47; 87.97 | - | 2.58-26.26, rank 5 of 8/8 of 8 | 731.67; 733.89; 157.83; 145.67 | a+b |
| l4 ts1000 inge rel high-usage p50 ms | ts_doc 163.56 (old, n5); ts_doc_server 15.72 (ove, n3); ts_native 58.03 (ove, n3); ts_native_server 14.89 (ove, n3) | duckdb (n5) | 163.56; 13.73; 58.03; 13.00 | - | 1.67-18.38, rank 6 of 8/7 of 8/8 of 8 | 163.56; 118.18; 73.14; 15.44 | c+d? |
| l4 ts1000 inge rel grouped, ordered, limited p50 ms | ts_doc 3134.15 (old, n5); ts_doc_server 301.49 (ove, n3); ts_native 0.14 (ove, n3); ts_native_server 0.16 (ove, n3) | questdb (n5) | 1029.87; 301.49; 0.05; 0.16 | - | 0.00-107.28, rank 1 of 8/6 of 8/8 of 8 | 3134.15; 3156.42; 1.94; 2.14 | b |
| l4 ts1000 inge rel cold first query ms | ts_doc 134.22 (old, n5); ts_doc_server 78.82 (ove, n3); ts_native 290.78 (ove, n3); ts_native_server 3961.16 (ove, n3) | sqlite (n5) | 134.22; 7.59; 290.78; 381.33 | - | 6.07-305.02, rank 8 of 8 | 134.22; 143.59; 984.70; 172.19 | c |
| l4 ts1000 inge rel ingest points/s | ts_doc 70.73 (old, n5); ts_doc_server 47.62 (ove, n3); ts_native 1.16 (ove, n3); ts_native_server 3.70 (ove, n3) | duckdb (n5) | 70.73; 27.60; 1.16; 2.14 | - | 0.23-14.06, rank 2 of 8/4 of 8/7 of 8 | 70.73; 58.57; 1.26; 3.68 | c |
| l4 ts1000 inge rel ingest total s | ts_doc 70.73 (old, n5); ts_doc_server 47.62 (ove, n3); ts_native 1.16 (ove, n3); ts_native_server 3.70 (ove, n3) | duckdb (n5) | 70.73; 27.59; 1.16; 2.14 | - | 0.23-14.06, rank 2 of 8/4 of 8/7 of 8 | 70.73; 58.57; 1.26; 3.68 | c |
| lifecycle lc10k doc rel one write ms | embedded 2.13 (old, n5); server 2.46 (old, n5) | surrealdb_lifecycle (n5) | 2.13 | - | 2.13-2.46, rank 2 of 2 | 2.13; 2.46 | c |
| lifecycle lc10k doc rel write, then query ms | embedded 1.58 (old, n5); server 2.05 (old, n5) | surrealdb_lifecycle (n5) | 1.58 | - | 1.58-2.05, rank 2 of 2 | 1.58; 2.05 | c |
| lifecycle lc100k empt rel open and close ms (H) | embedded 4.90 (old, n5); server 4.85 (old, n5) | surrealdb_lifecycle (n5) | 4.90 | - | 4.85-4.90, rank 2 of 2 | 4.90; 4.85 | c |
| lifecycle lc100k empt rel one query ms | embedded 4.86 (old, n5); server 5.71 (old, n5) | surrealdb_lifecycle (n5) | 4.86 | - | 4.86-5.71, rank 2 of 2 | 4.86; 5.71 | c |
| lifecycle lc100k empt rel one write ms | embedded 5.43 (old, n5); server 5.93 (old, n5) | surrealdb_lifecycle (n5) | 5.43 | - | 5.43-5.93, rank 2 of 2 | 5.43; 5.93 | c |
| lifecycle lc100k empt rel write, then query ms | embedded 5.24 (old, n5); server 6.21 (old, n5) | surrealdb_lifecycle (n5) | 5.24 | - | 5.24-6.21, rank 2 of 2 | 5.24; 6.21 | c |
| lifecycle lc10k empt rel open and close ms (H) | embedded 4.35 (old, n5); server 5.05 (old, n5) | surrealdb_lifecycle (n5) | 4.35 | - | 4.35-5.05, rank 2 of 2 | 4.35; 5.05 | c |
| lifecycle lc10k empt rel one query ms | embedded 4.54 (old, n5); server 5.86 (old, n5) | surrealdb_lifecycle (n5) | 4.54 | - | 4.54-5.86, rank 2 of 2 | 4.54; 5.86 | c |
| lifecycle lc10k empt rel one write ms | embedded 4.98 (old, n5); server 5.50 (old, n5) | surrealdb_lifecycle (n5) | 4.98 | - | 4.98-5.50, rank 2 of 2 | 4.98; 5.50 | c |
| lifecycle lc10k empt rel write, then query ms | embedded 5.32 (old, n5); server 6.01 (old, n5) | surrealdb_lifecycle (n5) | 5.32 | - | 5.32-6.01, rank 2 of 2 | 5.32; 6.01 | c |
| lifecycle lc10m empt rel open and close ms (H) | embedded 5.56 (old, n5); server 6.94 (old, n5) | surrealdb_lifecycle (n5) | 5.56 | - | 5.56-6.94, rank 2 of 2 | 5.56; 6.94 | c |
| lifecycle lc10m empt rel one query ms | embedded 4.55 (old, n5); server 5.88 (old, n5) | surrealdb_lifecycle (n5) | 4.55 | - | 4.55-5.88, rank 2 of 2 | 4.55; 5.88 | c |
| lifecycle lc10m empt rel one write ms | embedded 5.41 (old, n5); server 6.73 (old, n5) | surrealdb_lifecycle (n5) | 5.41 | - | 5.41-6.73, rank 2 of 2 | 5.41; 6.73 | c |
| lifecycle lc10m empt rel write, then query ms | embedded 5.22 (old, n5); server 6.25 (old, n5) | surrealdb_lifecycle (n5) | 5.22 | - | 5.22-6.25, rank 2 of 2 | 5.22; 6.25 | c |
| lifecycle lc1m empt rel open and close ms (H) | embedded 4.41 (old, n5); server 4.79 (old, n5) | surrealdb_lifecycle (n5) | 4.41 | - | 4.41-4.79, rank 2 of 2 | 4.41; 4.79 | c |
| lifecycle lc1m empt rel one query ms | embedded 4.64 (old, n5); server 5.56 (old, n5) | surrealdb_lifecycle (n5) | 4.64 | - | 4.64-5.56, rank 2 of 2 | 4.64; 5.56 | c |
| lifecycle lc1m empt rel one write ms | embedded 5.12 (old, n5); server 6.06 (old, n5) | surrealdb_lifecycle (n5) | 5.12 | - | 5.12-6.06, rank 2 of 2 | 5.12; 6.06 | c |
| lifecycle lc1m empt rel write, then query ms | embedded 5.14 (old, n5); server 6.03 (old, n5) | surrealdb_lifecycle (n5) | 5.14 | - | 5.14-6.03, rank 2 of 2 | 5.14; 6.03 | c |
| lifecycle lc10k ts rel open and close ms (H) | embedded 1.86 (old, n5); server 2.15 (old, n5) | surrealdb_lifecycle (n5) | 1.86 | - | 1.86-2.15, rank 2 of 2 | 1.86; 2.15 | c |
| lifecycle lc10k ts rel one write ms | embedded 2.56 (old, n5); server 2.69 (old, n5) | surrealdb_lifecycle (n5) | 2.56 | - | 2.56-2.69, rank 2 of 2 | 2.56; 2.69 | c |
| lifecycle lc10k ts rel write, then query ms | embedded 2.03 (old, n5); server 2.32 (old, n5) | surrealdb_lifecycle (n5) | 2.03 | - | 2.03-2.32, rank 2 of 2 | 2.03; 2.32 | c |
