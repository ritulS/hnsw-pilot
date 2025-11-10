cmake_minimum_required(VERSION 3.16)
project(hnsw_phase1 CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_BUILD_TYPE Release)

# Optimization flags (no -fopenmp here)
add_compile_options(-O3 -march=native -DNDEBUG)

include_directories(extern/hnswlib)

add_executable(hnsw_bench bench.cpp)

find_package(OpenMP REQUIRED)
target_link_libraries(hnsw_bench PRIVATE OpenMP::OpenMP_CXX pthread)
