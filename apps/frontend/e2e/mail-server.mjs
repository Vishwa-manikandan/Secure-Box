/**
 * A mail server for tests. It takes any message on SMTP_PORT and shows the
 * newest one for an address at http://127.0.0.1:HTTP_PORT/?to=address.
 */
import http from "node:http";
import net from "node:net";

const inbox = new Map();

net
  .createServer((socket) => {
    let buffer = "";
    let to = "";
    let reading = false;
    const say = (line) => socket.write(`${line}\r\n`);
    socket.setEncoding("utf8");
    socket.on("error", () => undefined);
    socket.on("data", (chunk) => {
      buffer += chunk;
      for (;;) {
        const end = buffer.indexOf(reading ? "\r\n.\r\n" : "\r\n");
        if (end < 0) return;
        const part = buffer.slice(0, end);
        buffer = buffer.slice(end + (reading ? 5 : 2));
        if (reading) {
          reading = false;
          inbox.set(to, part);
          say("250 OK");
        } else if (/^DATA$/i.test(part)) {
          reading = true;
          say("354 Go on");
        } else if (/^QUIT$/i.test(part)) {
          say("221 Bye");
          socket.end();
        } else {
          to = /^RCPT TO:<([^>]+)>/i.exec(part)?.[1] ?? to;
          say("250 OK");
        }
      }
    });
    say("220 test");
  })
  .listen(Number(process.env.SMTP_PORT), "127.0.0.1");

http
  .createServer((request, response) => {
    const to = new URL(request.url ?? "/", "http://127.0.0.1").searchParams.get("to");
    response.end(to ? (inbox.get(to) ?? "") : "ready");
  })
  .listen(Number(process.env.HTTP_PORT), "127.0.0.1");
