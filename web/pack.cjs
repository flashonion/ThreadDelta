// Use the same gzip encoder and header on every platform.
const fs = require("node:fs");
const {gzipSync} = require("fflate");
const wasm = fs.readFileSync(require.resolve("sql.js/dist/sql-wasm.wasm"));
process.stdout.write(Buffer.from(gzipSync(wasm, {mtime: 0,level:9})).toString("base64"));
