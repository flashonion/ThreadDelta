// Run a separate, disposable SQLite instance for each selected folder. The
// embedded runtime and both File objects are supplied by the offline page.
self.onmessage = async ({
  data: { wasm, desktop, server, includeTitles, serverOnly },
}) => {
  let error = "runtime";
  try {
    const gzip = Uint8Array.from(atob(wasm), (c) => c.charCodeAt(0));
    const stream = new Blob([gzip])
      .stream()
      .pipeThrough(new DecompressionStream("gzip"));
    const wasmBinary = new Uint8Array(await new Response(stream).arrayBuffer());
    const SQL = await initSqlJs({
      wasmBinary,
      print: () => {},
      printErr: () => {},
    });
    const titles =
      includeTitles === true && serverOnly !== true ? new Map() : null;
    async function read(file, kind) {
      error = "read";
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (bytes.length !== file.size) throw Error();
      error = kind;
      return SQLiteRead.read(
        SQL,
        kind,
        bytes,
        kind === "server" ? titles : null,
      );
    }
    const result = {
      format: "ThreadDelta/projects-1",
      desktop: serverOnly === true ? null : await read(desktop, "desktop"),
      server: await read(server, "server"),
    };
    self.postMessage(titles ? { result, titles } : { result });
  } catch {
    self.postMessage({ error });
  }
};
