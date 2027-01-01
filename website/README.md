# BloodVector website

From the website directory, serve locally with `python3 -m http.server 8000 --directory dist --bind 127.0.0.1` and open http://127.0.0.1:8000/. Deploy dist as static files. Allow same-origin fetch and WebAssembly compilation in your CSP.

The playground runs in the browser. JavaScript converts text to case-folded word counts, then passes a float32 matrix to Blood. Each call builds an isolated in-memory Store, optionally indexes it, and returns top-k IDs and cosine distances. The UI displays 1 minus distance. The temporary records disappear on reload. No model, disk API or server participates. The hero is a separate scripted Python tutorial.

## Rebuild

Engine snapshot from https://github.com/abhinab1751/BloodVector/tree/4516a1a2d40aa2dbe87a74e33ee865fa22d1feec/engine/src
Keep collection, store, metrics, search and hnsw intact. memory.blood includes the Memory struct only, since the disk journal and agent worker are outside the browser build. browser.blood supplies the exported ABI. Blood 0.0.28 and LLVM 19 wasm-ld were used.

    python3 build.py
    python3 -m pip install bloodvector==0.1.0
    python3 tests/parity.py

Set BLOOD_WASM_LD to the absolute wasm-ld path if needed. Tests use Node 20+ and Python 3.10+ on a platform supported by the native wheel. Benchmark numbers are historical Mac results, not browser performance.

## Vercel

Import the repository with the repository root as the project root. The root vercel.json runs the WebAssembly smoke tests and publishes only website/dist. No API keys, database service or server functions are required. After changing the Blood engine, rebuild and commit the updated Wasm file before deployment.
