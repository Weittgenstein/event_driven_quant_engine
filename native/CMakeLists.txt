cmake_minimum_required(VERSION 3.20)
project(quant_ticks LANGUAGES CXX)

option(TICK_SANITIZERS "Build the standalone address and UB checks (GCC/Clang)" OFF)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_library(quant_ticks SHARED ticks.cpp)
if(TICK_SANITIZERS)
    if(NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        message(FATAL_ERROR "TICK_SANITIZERS requires GCC or Clang")
    endif()
    # Link the sanitizer runtimes into the test runner too.
    target_compile_options(quant_ticks PUBLIC -fsanitize=address,undefined
                           -fno-omit-frame-pointer -fno-sanitize-recover=all)
    target_link_options(quant_ticks PUBLIC -fsanitize=address,undefined)
endif()

include(CTest)
if(BUILD_TESTING)
    add_executable(check_ticks check_ticks.cpp)
    target_link_libraries(check_ticks PRIVATE quant_ticks)
    add_test(NAME check_ticks COMMAND check_ticks)
endif()
