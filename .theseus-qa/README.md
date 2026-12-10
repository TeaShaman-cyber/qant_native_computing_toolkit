# SDK v2.5.1 function-level quality study
Source revision 71d7cefe2882a75a953c39b7bb84a878455d779e. No SDK production changes.

RCA 0.0.25 binary SHA256 59eb8762ccd0dc18fc08d1aa8ef34a43c3e650993bca51ec58e642bb38cb41ee.
Collect static spaces with rust-code-analysis-cli -p src -m -O json -o METRICS -w.
For each named outer source function, CC = 1 + sum of lexical decisions including closures (RCA cyclomatic sum minus number of function/closure spaces plus one). RCA counts Rust error propagation and macros according to its parser. Cognitive complexity is RCA's own measure, not Sonar's. Separate test scopes. Two driver files contain external declarations, not bodies; closed implementations outside scope. build.rs outside this function study.

LLVM JSON root attribution requires same file, encoded function name and exact outer line span. Include lexical closure regions, deduplicate identical source coordinates within a build; separate builds and preserve unknown. LCOV DA unique lines within matched function span, separate per-build coverage. CRAP formula CC + CC^2*(1-coverage)^3 with line or code-region coverage proxy; neither is basis-path coverage. No branch instrumentation in these LLVM profiles. Best/worst are min/max observed score across builds, not a union of tests or a gate. Source SHA256 and profile hashes retained. Macro-generated region/line counts can diverge greatly; interpret in context, not a refactoring mandate.

Reproduce with python3 rust_crap.py --root SDK --metrics METRICS --profile native=NATIVE_JSON --profile python=PYTHON_JSON --profile c=C_JSON --lcov native=NATIVE_LCOV --lcov python=PYTHON_LCOV --lcov c=C_LCOV --output REPORT.
Raw profiles: Materials Lab runs 48539908847, 48539908801 (native and Python), 48549027970 (C). Exact source hashes checked for native/Python; C source revision and artifact manifest checked. RCA static results from clean pinned source. Sonar latest analysis separate native Rust + Python line/branch report; no C-call profile incorporated into Sonar. Full source and hardware behavior not established.
