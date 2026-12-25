process.env.PORT ??= "3020";
process.env.HOSTNAME ??= "127.0.0.1";
process.chdir(".next-e2e/standalone");
await import(new URL("../../.next-e2e/standalone/server.js", import.meta.url));
