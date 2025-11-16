#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <map>
#include <iomanip>
#include <iostream>
#include <memory> 
#include <numeric>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>
#include <unistd.h> 

#include "extern/hnswlib/hnswlib/hnswlib.h"


//  g++ -O2 -fopenmp -std=c++17 bench.cpp -o hnsw_bench
//  numactl --cpunodebind=0 --membind=2 ./hnsw_bench --base data/sift_base.fbin --query data/sift_query.fbin --out_csv pure_dram_results.csv

struct Args {
    std::string base = "gist/gist_base.fbin"; // Path to base vectors
    std::string query = "gist/gist_query.fbin"; // Path to query vectors
    std::string metric = "l2";
    int M = 32;                              // HNSW graph out-degree (higher = more memory & better recall)
    int efC = 200;                           // efConstruction: controls quality/cost during build
    int efS = 64;                            // efSearch at query time: higher trades latency for recall
    int k = 10;                              // Top-k nearest neighbors per query
    int threads = 1;                        // Desired query threads (we keep build fixed at 4 below)
    double warmup_frac = 0.10;               // Fraction of queries to pre-touch before timing
    std::string out_csv = "";                
};

// Print CLI help with defaults and brief explanations.
static void usage(const char* prog) {
    std::cerr <<
      "Usage: " << prog << " [options]\n"
      "  --base <file.fbin>        base vectors (.fbin with [Nb,dim] header)\n"
      "  --query <file.fbin>       query vectors (.fbin with [Nq,dim] header)\n"
      "  --metric l2|ip            distance metric (default l2)\n"
      "  --M <int>                 HNSW M (default 32)\n"
      "  --efC <int>               efConstruction (default 200)\n"
      "  --efS <int>               efSearch (default 64)\n"
      "  --k <int>                 top-k (default 10)\n"
      "  --threads <int>           query threads (default 32)\n"
      "  --warmup_frac <0..1>      fraction of queries to warm (default 0.10)\n"
      "  --out_csv <path.csv>      write per-query latency us (optional)\n";
}

// Minimal option parser: validates types/ranges and fills Args.
static Args parse(int argc, char** argv) {
    Args a;
    auto need = [&](int i){ if (i+1>=argc) throw std::runtime_error("missing value for " + std::string(argv[i])); };
    for (int i=1;i<argc;i++){
        std::string s(argv[i]);
        if      (s=="--base")        { need(i); a.base   = argv[++i]; }
        else if (s=="--query")       { need(i); a.query  = argv[++i]; }
        else if (s=="--metric")      { need(i); a.metric = argv[++i]; }
        else if (s=="--M")           { need(i); a.M      = std::stoi(argv[++i]); }
        else if (s=="--efC")         { need(i); a.efC    = std::stoi(argv[++i]); }
        else if (s=="--efS")         { need(i); a.efS    = std::stoi(argv[++i]); }
        else if (s=="--k")           { need(i); a.k      = std::stoi(argv[++i]); }
        else if (s=="--threads")     { need(i); a.threads= std::stoi(argv[++i]); }
        else if (s=="--warmup_frac") { need(i); a.warmup_frac = std::stod(argv[++i]); }
        else if (s=="--out_csv")     { need(i); a.out_csv= argv[++i]; }
        else if (s=="-h"||s=="--help"){ usage(argv[0]); std::exit(0); }
        else { std::cerr << "Unknown arg: " << s << "\n"; usage(argv[0]); std::exit(1); }
    }
    // Basic guards to make misconfigurations fail fast:
    if (a.metric!="l2" && a.metric!="ip") throw std::runtime_error("metric must be l2 or ip");
    if (a.warmup_frac < 0.0 || a.warmup_frac > 1.0) throw std::runtime_error("warmup_frac must be in [0,1]");
    return a;
}

// Returns the flat float buffer; sets out params n (#vectors) and d (dimension).
static std::vector<float> load_fbin(const std::string& path, uint32_t& n, uint32_t& d) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("open failed: " + path);

    // Read header: 4 bytes Nb, 4 bytes dim (both little-endian uint32)
    f.read(reinterpret_cast<char*>(&n), 4);
    f.read(reinterpret_cast<char*>(&d), 4);
    if (!f) throw std::runtime_error("header read failed: " + path);

    // Payload: Nb * d floats
    std::vector<float> buf(size_t(n) * d);
    f.read(reinterpret_cast<char*>(buf.data()), sizeof(float) * buf.size());
    if (!f) throw std::runtime_error("payload short read: " + path);

    return buf;
}

static double percentile_us(std::vector<double>& us, double q) {
    if (us.empty()) return 0.0;
    auto nth = size_t(std::clamp(q, 0.0, 1.0) * (us.size()-1));
    std::nth_element(us.begin(), us.begin()+nth, us.end());
    return us[nth];
}

int main(int argc, char** argv) try {
    Args args = parse(argc, argv);

    // 1) Load datasets into one flat buffer each; base and query
    uint32_t Nb, Db, Nq, Dq;
    auto base = load_fbin(args.base, Nb, Db);
    auto query = load_fbin(args.query, Nq, Dq);
    if (Db != Dq) throw std::runtime_error("base/query dimension mismatch.");
    const int dim = (int)Db;

    std::cerr << "[cfg] base=" << args.base << " (N=" << Nb << ", d=" << dim << ")\n";
    std::cerr << "[cfg] query="<< args.query<< " (N=" << Nq << ", d=" << dim << ")\n";
    std::cerr << "[cfg] M="<<args.M<<" efC="<<args.efC<<" efS="<<args.efS
              <<" k="<<args.k<<" threads="<<args.threads<<" metric="<<args.metric << "\n";

    // 2) Construct HNSW index
    std::unique_ptr<hnswlib::SpaceInterface<float>> space;
    if (args.metric == "l2") {
        space = std::make_unique<hnswlib::L2Space>(dim);
    } else { // "ip"
        space = std::make_unique<hnswlib::InnerProductSpace>(dim);
    }
    hnswlib::HierarchicalNSW<float> index(space.get(), (size_t)Nb, args.M, args.efC);

    // Build timing start
    auto t0 = std::chrono::high_resolution_clock::now();

    // Add base vectors into the HNSW index
    #pragma omp parallel for schedule(static) num_threads(4)
    for (int64_t i=0; i < (int64_t)Nb; ++i) {
        index.addPoint(base.data() + size_t(i)*dim, (size_t)i);
    }

    // Build timing end
    auto t1 = std::chrono::high_resolution_clock::now();
    // Memory footprint capture
    size_t rss_kb = 0;
    {
        std::ifstream status("/proc/self/status");
        std::string line;
        while (std::getline(status, line)) {
            if (line.substr(0, 6) == "VmRSS:") {
                std::istringstream iss(line.substr(6));
                iss >> rss_kb;
                break;
            }
        }
    }

    // ------------------------------
    // 3) Warmup phase
    //    - Touch a slice (warmup_frac) of the query set to reduce cold-start bias.
    //    - This is useful for CXL vs DRAM comparisons: you can compare "cold" vs
    //      "warm" regimes and verify whether placement/migration is behaving.
    // ------------------------------
    size_t warm_n = std::min<size_t>(Nq, std::max<size_t>(1, (size_t)(args.warmup_frac * Nq)));
    index.setEf(args.efS);
    for (size_t i=0; i < warm_n; i++) {
        (void)index.searchKnn(query.data() + i*dim, args.k);
    }

    // ------------------------------
    // 4) Timed queries
    //    - We measure per-query latency in microseconds.
    //    - NOTE: num_threads is intentionally set to 1 to capture *single-query*
    //      latency distribution without parallel interference. For QPS scaling
    //      studies, you can change this to "args.threads" and decide whether
    //      to measure *overall* throughput vs *per-query* latency under load.
    // ------------------------------
    std::vector<double> lat_us(Nq);
    auto t2 = std::chrono::high_resolution_clock::now();

    #pragma omp parallel for schedule(static) num_threads(args.threads)
    for (int i=0; i < Nq; i++) {
        auto qs = std::chrono::high_resolution_clock::now();
        auto res = index.searchKnn(query.data()+size_t(i)*dim, args.k);
        auto qe = std::chrono::high_resolution_clock::now();
        lat_us[i] = std::chrono::duration<double, std::micro>(qe-qs).count();
    }
    auto t3 = std::chrono::high_resolution_clock::now();

    // ------------------------------
    // 5) Aggregate metrics
    //    - BUILD_s: total build wall time (s)
    //    - QUERY_s: total timed-query window (s)
    //    - QPS: Nq / QUERY_s
    //    - P50/P95/P99 per-query latency (us), via nth_element percentiles
    // ------------------------------
    double build_s = std::chrono::duration<double>(t1-t0).count();
    double query_s = std::chrono::duration<double>(t3-t2).count();
    double qps     = (Nq>0 && query_s>0) ? (double)Nq / query_s : 0.0;

    auto lat_copy = lat_us;
    double p50 = percentile_us(lat_copy, 0.50);
    double p95 = percentile_us(lat_copy, 0.95);
    double p99 = percentile_us(lat_copy, 0.99);

    // ------------------------------
    // 6) Print results (machine-friendly)
    //    - Use "key value" lines so grep/join is easy.
    //    - Also print PID and a hint for placement validation tooling.
    // ------------------------------
    std::cout << std::fixed << std::setprecision(6);
    std::cout << "PID "      << getpid() << "\n";
    std::cout << "BUILD_s "  << build_s  << "\n";
    std::cout << "QUERY_s "  << query_s  << "\n";
    std::cout << "QPS "      << qps      << "\n";
    std::cout << "P50_us "   << p50      << "\n";
    std::cout << "P95_us "   << p95      << "\n";
    std::cout << "P99_us "   << p99      << "\n";
    std::cout << "RSS_KB " << rss_kb << "\n";

    // Helpful runtime hint: while the process is alive, sanity-check NUMA/CXL placement.
    // - numastat -p <PID> : per-node faults/allocations
    // - /proc/<PID>/numa_maps : per-VMA policy and page distribution (look for 'N0=, N1=, ...')
    std::cerr << "[hint] Verify placement with: numastat -p " << getpid()
              << "  &&  head -n 40 /proc/" << getpid() << "/numa_maps\n";

    // ------------------------------
    // 7) Optional CSV dump of per-query latencies
    //    - Schema: qid,latency_us
    //    - You can ingest this into your Python pipeline (pandas) to compute
    //      distributions, overlay hot/cold, and plot DRAM vs CXL deltas.
    // ------------------------------
    if (!args.out_csv.empty()) {
        std::ofstream ofs(args.out_csv);
        ofs << "qid,latency_us\n";
        for (size_t i=0;i<lat_us.size();++i)
            ofs << i << "," << std::setprecision(3) << lat_us[i] << "\n";
        std::cerr << "[write] " << args.out_csv << " (" << lat_us.size() << " rows)\n";
    }

    return 0;

} catch (const std::exception& e){
    // Fail fast with a clear message if any step breaks (I/O, header mismatch, etc.)
    std::cerr << "ERROR: " << e.what() << "\n";
    return 1;
}

